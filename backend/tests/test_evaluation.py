import json
from math import log2

import pytest
from pydantic import ValidationError
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.evaluation import results, runner
from app.evaluation.dataset import Benchmark, Evidence, load_benchmark, read_files
from app.evaluation.metrics import (
    ndcg_at_k,
    precision_at_k,
    recall_at_k,
    reciprocal_rank,
)
from app.llm import generator
from app.llm.generator import GeneratedAnswer
from app.models import User, Workspace
from app.retrieval import vector_store

# Worked out by hand: useful results at positions 2 and 4, three exist in total.
RANKING = [False, True, False, True, False]


def test_metrics_match_hand_calculation():
    assert recall_at_k(RANKING, 3, 5) == pytest.approx(2 / 3)
    assert recall_at_k(RANKING, 3, 2) == pytest.approx(1 / 3)
    assert precision_at_k(RANKING, 5) == pytest.approx(2 / 5)
    assert reciprocal_rank(RANKING) == 1 / 2
    gained = 1 / log2(3) + 1 / log2(5)
    best = 1 / log2(2) + 1 / log2(3) + 1 / log2(4)
    assert ndcg_at_k(RANKING, 3, 5) == pytest.approx(gained / best)


def test_metrics_of_perfect_and_empty_rankings():
    assert ndcg_at_k([True, True, False], 2, 3) == 1
    # More useful results exist than fit in the first k: still perfect.
    assert ndcg_at_k([True, True], 9, 2) == 1
    assert reciprocal_rank([]) == 0
    assert precision_at_k([], 5) == 0  # missing results count as wrong
    assert ndcg_at_k([False] * 5, 1, 5) == 0


def test_evidence_ignores_line_breaks_but_not_the_file():
    evidence = Evidence(file="a.py", text="def login(name):")
    assert evidence.is_in("a.py", "x = 1\ndef  login(name):\n    pass")
    assert not evidence.is_in("b.py", "def login(name):")
    assert not evidence.is_in("a.py", "def logout(name):")


def test_real_benchmark_is_complete():
    """Every proof must exist in the files that the benchmark searches."""
    benchmark = load_benchmark()
    assert len(benchmark.questions) == 50
    files = {path: data.decode() for path, data in read_files(benchmark)}
    assert not any(path.startswith("backend/") for path in files)
    for question in benchmark.questions:
        for evidence in question.evidence:
            assert evidence.is_in(evidence.file, files[evidence.file]), question.id


def make_benchmark(*questions):
    return Benchmark.model_validate(
        {
            "commit": "0" * 40,
            "files": [],
            "questions": [
                {
                    "id": number,
                    "kind": "no_answer" if proof is None else "conceptual",
                    "question": text,
                    "expected_answer": "",
                    "key_facts": [] if proof is None else ["blue"],
                    "evidence": [] if proof is None else [proof],
                }
                for number, (text, proof) in enumerate(questions, start=1)
            ],
        }
    )


SKY = ("Which color is the sky?", {"file": "docs/sky.md", "text": "sky is blue"})
UNKNOWN = ("Who won the game?", None)


def test_benchmark_rejects_mistakes():
    data = make_benchmark(SKY, UNKNOWN).model_dump()
    data["questions"][1]["id"] = 1
    with pytest.raises(ValidationError, match="same id"):
        Benchmark.model_validate(data)
    data = make_benchmark(SKY).model_dump()
    data["questions"][0]["evidence"] = []
    with pytest.raises(ValidationError, match="no evidence"):
        Benchmark.model_validate(data)


@pytest.fixture
def small_files(monkeypatch, qdrant):
    files = [
        ("docs/sky.md", b"On a clear day the sky is blue."),
        ("docs/soup.md", b"Cook the tomato soup for twenty minutes."),
        ("app/__init__.py", b""),  # empty files are skipped
    ]
    monkeypatch.setattr(runner, "read_files", lambda _: files)
    monkeypatch.setattr(runner, "COLLECTION", "nexus_knowledge_benchmark_test")


def test_comparison_and_cleanup(small_files, test_engine):
    before = settings.STORAGE_DIR, settings.QDRANT_COLLECTION
    benchmark = make_benchmark(SKY, UNKNOWN)
    with runner.prepared_corpus(test_engine, benchmark) as corpus:
        report = runner.compare_methods(corpus, benchmark)

    assert (report.documents, report.chunks) == (2, 2)
    assert [m.method for m in report.methods] == [
        "dense", "keyword", "hybrid", "reranked",
    ]
    for method in report.methods:
        assert method.overall.questions == 1  # not the one without an answer
        assert method.overall.first_is_correct == 1
        assert method.overall.found_in_chat_text == 1
        assert report.questions[0].ranks[method.method] == [1]

    # Nothing is left.
    assert (settings.STORAGE_DIR, settings.QDRANT_COLLECTION) == before
    assert not vector_store._client().collection_exists(runner.COLLECTION)
    with Session(test_engine) as db:
        assert db.scalar(select(func.count()).select_from(User)) == 0
        assert db.scalar(select(func.count()).select_from(Workspace)) == 0


def test_unknown_evidence_stops_the_run(small_files, test_engine):
    before = settings.STORAGE_DIR, settings.QDRANT_COLLECTION
    wrong = ("Which color?", {"file": "docs/sky.md", "text": "sky is green"})
    with pytest.raises(ValueError, match="Question 1"):
        with runner.prepared_corpus(test_engine, make_benchmark(wrong)):
            pass
    assert (settings.STORAGE_DIR, settings.QDRANT_COLLECTION) == before


def test_answers_are_checked(small_files, test_engine, monkeypatch):
    def fake_model(instructions, prompt, form):
        if "Who won" in json.loads(prompt)["question"]:
            return GeneratedAnswer(answered=False, quotes=[], answer="")
        return GeneratedAnswer(
            answered=True,
            quotes=["the sky is blue", "Cook the tomato soup"],
            answer="It is Blue.",
        )

    monkeypatch.setattr(generator, "generate", fake_model)
    benchmark = make_benchmark(SKY, UNKNOWN)
    with runner.prepared_corpus(test_engine, benchmark) as corpus:
        summary = runner.check_answers(corpus, benchmark, per_kind=3).summary

    assert (summary.answerable, summary.answered, summary.with_key_facts) == (1, 1, 1)
    # The second quote exists, but proves nothing about the sky.
    assert (summary.citations, summary.correct_citations) == (2, 1)
    assert (summary.unanswerable, summary.correctly_refused) == (1, 1)


def test_results_endpoint(api, alice, tmp_path, monkeypatch):
    assert api.get("/api/v1/evaluation/results").status_code == 401

    monkeypatch.setattr(results, "RESULTS_DIR", tmp_path)
    response = api.get("/api/v1/evaluation/results", headers=alice)
    assert response.json() == {"retrieval": None, "answers": None}

    report = results.RetrievalReport(
        created_at="2026-12-31T00:00:00Z",
        commit="0" * 40,
        documents=1,
        chunks=1,
        methods=[],
        questions=[],
    )
    results.save(report)
    response = api.get("/api/v1/evaluation/results", headers=alice)
    assert response.json()["retrieval"]["documents"] == 1
