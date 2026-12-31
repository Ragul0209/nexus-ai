from fastapi import APIRouter

from app.core.dependencies import CurrentUser
from app.evaluation import results
from app.evaluation.results import AnswerReport, RetrievalReport
from app.schemas.evaluation import EvaluationResponse

router = APIRouter(prefix="/evaluation", tags=["Evaluation"])


# There is no endpoint to start a benchmark: it keeps the computer busy for
# minutes, so only the developer can do that, with app/evaluation/runner.py.
@router.get("/results", response_model=EvaluationResponse)
def get_results(_: CurrentUser) -> EvaluationResponse:
    """How well the search methods and the answers did in the benchmark.

    It is about this project's own files, never about a user's documents.
    """
    return EvaluationResponse(
        retrieval=results.load(RetrievalReport), answers=results.load(AnswerReport)
    )
