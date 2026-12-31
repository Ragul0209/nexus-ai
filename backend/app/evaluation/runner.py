"""Measure the search methods and the answers with the benchmark.

    python -m app.evaluation.runner              compare the search methods
    python -m app.evaluation.runner --answers 3  answer 3 questions of each kind

It leaves nothing behind: all database work is undone at the end, and files and
vectors go to a temporary folder and a collection of their own.
"""

import argparse
import tempfile
import time
import uuid
from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from statistics import mean, median

from sqlalchemy import Engine, select
from sqlalchemy.orm import Session

from app.api.v1.search import SEARCH_METHODS
from app.core.config import LLMProvider, settings
from app.db.session import engine as app_engine
from app.evaluation import results
from app.evaluation.dataset import (
    Benchmark,
    Question,
    QuestionKind,
    load_benchmark,
    read_files,
)
from app.evaluation.metrics import (
    ndcg_at_k,
    precision_at_k,
    recall_at_k,
    reciprocal_rank,
)
from app.ingestion.extractors import ExtractionError
from app.models import Chunk, Document, User, Workspace
from app.retrieval import embeddings, vector_store
from app.retrieval.context import assemble_passages
from app.services import chat_service, document_service

COLLECTION = "nexus_knowledge_benchmark"
RESULTS_PER_QUESTION = 10
CHUNKS_PER_STEP = 8


@dataclass(frozen=True)
class Corpus:
    """The benchmark's files, uploaded and indexed."""

    db: Session
    workspace_id: uuid.UUID
    documents: int
    chunks: int
    correct_ids: dict[int, set[uuid.UUID]]  # question id -> chunks with the proof


@dataclass(frozen=True)
class Measurement:
    correct: list[bool]  # for each result, best first
    total: int  # correct chunks that exist
    in_chat_text: bool
    ms: float


@contextmanager
def prepared_corpus(engine: Engine, benchmark: Benchmark) -> Iterator[Corpus]:
    old_storage, old_collection = settings.STORAGE_DIR, settings.QDRANT_COLLECTION
    with tempfile.TemporaryDirectory() as folder, engine.connect() as connection:
        # Perhaps the last run was interrupted.
        vector_store.delete_collection(COLLECTION)
        transaction = connection.begin()
        settings.STORAGE_DIR = Path(folder)
        settings.QDRANT_COLLECTION = COLLECTION
        try:
            # "commit" inside this session only ends a step of the transaction.
            with Session(
                bind=connection, join_transaction_mode="create_savepoint"
            ) as db:
                workspace_id, documents = _upload_files(db, benchmark)
                chunks = _save_vectors(db, workspace_id)
                yield Corpus(
                    db,
                    workspace_id,
                    documents,
                    len(chunks),
                    {
                        question.id: _correct_chunks(question, chunks)
                        for question in benchmark.questions
                    },
                )
        finally:
            transaction.rollback()
            try:
                vector_store.delete_collection(COLLECTION)
            finally:
                settings.STORAGE_DIR = old_storage
                settings.QDRANT_COLLECTION = old_collection


def _upload_files(db: Session, benchmark: Benchmark) -> tuple[uuid.UUID, int]:
    user = User(
        username="Benchmark",
        email=f"{uuid.uuid4()}@benchmark.invalid",
        password_hash="nobody can log in with this",
    )
    workspace = Workspace(owner=user, name="Benchmark")
    db.add(workspace)
    db.commit()
    workspace_id, user_id = workspace.id, user.id
    documents = 0
    for path, data in read_files(benchmark):
        folder, _, name = path.rpartition("/")
        try:
            document_service.upload_document(
                db, workspace_id, user_id, name, data, folder
            )
        except (ExtractionError, document_service.DuplicateContentError):
            continue  # an empty __init__.py
        documents += 1
    return workspace_id, documents


def _save_vectors(db: Session, workspace_id: uuid.UUID) -> list[tuple[str, Chunk]]:
    """Not with the indexing service, which would also index the user's files."""
    rows = db.execute(
        select(Document.file_name, Chunk)
        .join(Chunk, Chunk.document_id == Document.id)
        .where(Document.workspace_id == workspace_id)
        .order_by(Chunk.document_id, Chunk.chunk_index)
    ).all()
    by_document: dict[uuid.UUID, list[Chunk]] = {}
    for _, chunk in rows:
        by_document.setdefault(chunk.document_id, []).append(chunk)
    for document_id, chunks in by_document.items():
        for start in range(0, len(chunks), CHUNKS_PER_STEP):
            step = chunks[start : start + CHUNKS_PER_STEP]
            vector_store.save_vectors(
                workspace_id,
                document_id,
                step[0].version_id,
                [chunk.id for chunk in step],
                embeddings.embed_documents([chunk.content for chunk in step]),
            )
    return [(file_name, chunk) for file_name, chunk in rows]


def _correct_chunks(
    question: Question, chunks: Sequence[tuple[str, Chunk]]
) -> set[uuid.UUID]:
    correct: set[uuid.UUID] = set()
    for evidence in question.evidence:
        found = {
            chunk.id
            for file_name, chunk in chunks
            if evidence.is_in(file_name, chunk.content)
        }
        if not found:
            raise ValueError(
                f"Question {question.id}: no chunk of {evidence.file} "
                f"contains {evidence.text!r}"
            )
        correct |= found
    return correct


def compare_methods(corpus: Corpus, benchmark: Benchmark) -> results.RetrievalReport:
    questions = [q for q in benchmark.questions if q.evidence]
    measured: dict[str, dict[int, Measurement]] = {}
    for method, search in SEARCH_METHODS.items():
        # The first search loads models and the word index. Do not measure that.
        search(corpus.db, corpus.workspace_id, "warm up", RESULTS_PER_QUESTION)
        measured[method.value] = {
            question.id: _measure(corpus, search, question) for question in questions
        }
    return results.RetrievalReport(
        created_at=datetime.now(UTC),
        commit=benchmark.commit,
        documents=corpus.documents,
        chunks=corpus.chunks,
        methods=[
            results.MethodResult(
                method=method,
                overall=summarize(list(by_id.values())),
                by_kind={
                    kind: summarize([by_id[q.id] for q in questions if q.kind == kind])
                    for kind in QuestionKind
                    if any(q.kind == kind for q in questions)
                },
            )
            for method, by_id in measured.items()
        ],
        questions=[
            results.QuestionRanks(
                id=question.id,
                question=question.question,
                correct_chunks=len(corpus.correct_ids[question.id]),
                ranks={
                    method: [
                        rank
                        for rank, correct in enumerate(by_id[question.id].correct, 1)
                        if correct
                    ]
                    for method, by_id in measured.items()
                },
            )
            for question in questions
        ],
    )


def _measure(corpus: Corpus, search, question: Question) -> Measurement:
    started = time.perf_counter()
    found = search(
        corpus.db, corpus.workspace_id, question.question, RESULTS_PER_QUESTION
    )
    ms = (time.perf_counter() - started) * 1000
    correct_ids = corpus.correct_ids[question.id]
    passages = assemble_passages(
        found[: chat_service.MAX_PASSAGES], chat_service.MAX_PASSAGE_TOKENS
    )
    return Measurement(
        correct=[result.chunk.id in correct_ids for result in found],
        total=len(correct_ids),
        in_chat_text=any(p.source.chunk.id in correct_ids for p in passages),
        ms=ms,
    )


def summarize(measured: Sequence[Measurement]) -> results.Scores:
    return results.Scores(
        questions=len(measured),
        first_is_correct=mean(any(m.correct[:1]) for m in measured),
        found_in_top_5=mean(any(m.correct[:5]) for m in measured),
        recall_at_5=mean(recall_at_k(m.correct, m.total, 5) for m in measured),
        precision_at_5=mean(precision_at_k(m.correct, 5) for m in measured),
        mrr_at_10=mean(reciprocal_rank(m.correct[:10]) for m in measured),
        ndcg_at_10=mean(ndcg_at_k(m.correct, m.total, 10) for m in measured),
        found_in_chat_text=mean(m.in_chat_text for m in measured),
        median_ms=median(m.ms for m in measured),
    )


def check_answers(
    corpus: Corpus, benchmark: Benchmark, per_kind: int
) -> results.AnswerReport:
    """Slow: the language model needs about half a minute for each question."""
    checks = []
    for kind in QuestionKind:
        for question in [q for q in benchmark.questions if q.kind == kind][:per_kind]:
            checks.append(_check_answer(corpus, question))
            print(f"{checks[-1].seconds:5.0f} s  {question.question}", flush=True)
    answerable = [c for c in checks if c.kind != QuestionKind.NO_ANSWER]
    unanswerable = [c for c in checks if c.kind == QuestionKind.NO_ANSWER]
    local = settings.LLM_PROVIDER == LLMProvider.OLLAMA
    return results.AnswerReport(
        created_at=datetime.now(UTC),
        commit=benchmark.commit,
        model=settings.OLLAMA_MODEL if local else settings.GEMINI_MODEL,
        summary=results.AnswerSummary(
            answerable=len(answerable),
            answered=sum(c.answered for c in answerable),
            with_key_facts=sum(c.answered and c.has_key_facts is True for c in checks),
            citations=sum(c.citations for c in answerable),
            correct_citations=sum(c.correct_citations for c in answerable),
            unanswerable=len(unanswerable),
            correctly_refused=sum(not c.answered for c in unanswerable),
            median_seconds=median(c.seconds for c in checks),
        ),
        answers=checks,
    )


def _check_answer(corpus: Corpus, question: Question) -> results.AnswerCheck:
    started = time.perf_counter()
    answer = chat_service.answer_question(
        corpus.db, corpus.workspace_id, question.question
    )
    seconds = time.perf_counter() - started
    correct_ids = corpus.correct_ids[question.id]
    text = answer.answer.lower()
    return results.AnswerCheck(
        id=question.id,
        kind=question.kind,
        question=question.question,
        expected_answer=question.expected_answer,
        answered=answer.answered,
        answer=answer.answer,
        has_key_facts=(
            all(fact.lower() in text for fact in question.key_facts)
            if question.key_facts
            else None
        ),
        citations=len(answer.citations),
        correct_citations=sum(
            citation.source.chunk.id in correct_ids for citation in answer.citations
        ),
        # A refusal does not tell which passages were read.
        proof_was_read=(
            any(passage.chunk.id in correct_ids for passage in answer.passages)
            if answer.answered and question.evidence
            else None
        ),
        seconds=round(seconds, 1),
    )


def print_comparison(report: results.RetrievalReport) -> None:
    columns = [name for name in results.Scores.model_fields if name != "questions"]
    print(f"{report.documents} documents, {report.chunks} chunks\n")
    groups = ["overall", *report.methods[0].by_kind]
    for group in groups:
        print(f"{group:<12}" + "".join(f"{name:>20}" for name in columns))
        for method in report.methods:
            scores = method.overall if group == "overall" else method.by_kind[group]
            values = [getattr(scores, name) for name in columns]
            print(f"{method.method:<12}" + "".join(f"{v:>20.2f}" for v in values))
        print()


def main() -> None:
    parser = argparse.ArgumentParser(description="Run the benchmark")
    parser.add_argument(
        "--answers", type=int, metavar="N", help="answer N questions of each kind"
    )
    arguments = parser.parse_args()
    if arguments.answers is not None and arguments.answers < 1:
        parser.error("N must be at least 1")
    benchmark = load_benchmark()
    with prepared_corpus(app_engine, benchmark) as corpus:
        if arguments.answers is None:
            report = compare_methods(corpus, benchmark)
            print_comparison(report)
        else:
            report = check_answers(corpus, benchmark, arguments.answers)
            print(report.summary.model_dump_json(indent=2))
    print("Saved in", results.save(report))


if __name__ == "__main__":
    main()
