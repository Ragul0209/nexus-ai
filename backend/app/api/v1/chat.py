import logging

from fastapi import APIRouter, HTTPException, status

from app.core.dependencies import CurrentUser, DbSession, get_owned_workspace
from app.llm.generator import LanguageModelError
from app.retrieval.vector_store import VectorStoreError
from app.schemas.chat import ChatRequest, ChatResponse, CitationResponse
from app.schemas.search import SearchResult
from app.services import chat_service

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/chat", tags=["Chat"])


@router.post("", response_model=ChatResponse)
def chat(data: ChatRequest, current_user: CurrentUser, db: DbSession) -> ChatResponse:
    """Answer a question using only the workspace's documents.

    The model runs on this computer, unless the settings choose Gemini. Then
    the question and the best matching passages are sent to Google.
    """
    workspace = get_owned_workspace(data.workspace_id, current_user, db)
    try:
        result = chat_service.answer_question(db, workspace.id, data.question)
    except VectorStoreError:
        logger.exception("Search failed")
        raise HTTPException(
            status.HTTP_503_SERVICE_UNAVAILABLE,
            "Search is unavailable right now. Try again later",
        ) from None
    except LanguageModelError as error:
        raise HTTPException(
            status.HTTP_503_SERVICE_UNAVAILABLE, str(error)
        ) from None
    return ChatResponse(
        answered=result.answered,
        answer=result.answer,
        citations=[
            CitationResponse.from_citation(number, citation)
            for number, citation in enumerate(result.citations, start=1)
        ],
        passages=[SearchResult.from_retrieved(item) for item in result.passages],
    )
