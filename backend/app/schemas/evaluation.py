from pydantic import BaseModel

from app.evaluation.results import AnswerReport, RetrievalReport


class EvaluationResponse(BaseModel):
    """The newest benchmark results. None if that benchmark was never run."""

    retrieval: RetrievalReport | None
    answers: AnswerReport | None
