"""What a benchmark run found out, saved as JSON files in evaluation/results."""

from pathlib import Path

from pydantic import AwareDatetime, BaseModel

from app.evaluation.dataset import PROJECT_DIR, QuestionKind

RESULTS_DIR = PROJECT_DIR / "evaluation" / "results"


class Scores(BaseModel):
    """Averages over the questions. Everything but the time is from 0 to 1."""

    questions: int
    first_is_correct: float
    found_in_top_5: float  # at least one correct result
    recall_at_5: float
    precision_at_5: float
    mrr_at_10: float
    ndcg_at_10: float
    found_in_chat_text: float  # in what /chat would give the language model
    median_ms: float


class MethodResult(BaseModel):
    method: str
    overall: Scores
    by_kind: dict[QuestionKind, Scores]


class QuestionRanks(BaseModel):
    """Positions of the correct results in the top 10, for each method."""

    id: int
    question: str
    correct_chunks: int
    ranks: dict[str, list[int]]


class RetrievalReport(BaseModel):
    created_at: AwareDatetime
    commit: str  # of the files that were searched
    documents: int
    chunks: int
    methods: list[MethodResult]
    questions: list[QuestionRanks]


class AnswerCheck(BaseModel):
    id: int
    kind: QuestionKind
    question: str
    expected_answer: str
    answered: bool
    answer: str
    has_key_facts: bool | None  # None if there is nothing to compare
    citations: int
    correct_citations: int  # the quote comes from a chunk that holds the proof
    proof_was_read: bool | None  # was the proof in the text the model got?
    seconds: float


class AnswerSummary(BaseModel):
    answerable: int
    answered: int
    with_key_facts: int  # of the answered ones
    citations: int
    correct_citations: int
    unanswerable: int
    correctly_refused: int
    median_seconds: float


class AnswerReport(BaseModel):
    created_at: AwareDatetime
    commit: str
    model: str
    summary: AnswerSummary
    answers: list[AnswerCheck]


def save(report: RetrievalReport | AnswerReport) -> Path:
    path = _path(type(report))
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(report.model_dump_json(indent=2) + "\n", "utf-8", newline="\n")
    return path


def load[Report: (RetrievalReport, AnswerReport)](kind: type[Report]) -> Report | None:
    """None if this benchmark was never run."""
    try:
        return kind.model_validate_json(_path(kind).read_bytes())
    except FileNotFoundError:
        return None


def _path(kind: type) -> Path:
    name = "retrieval.json" if kind is RetrievalReport else "answers.json"
    return RESULTS_DIR / name
