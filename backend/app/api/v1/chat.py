import logging

from fastapi import APIRouter, HTTPException, status

from app.core.dependencies import (
    CurrentUser,
    DbSession,
    get_owned_conversation,
    get_owned_workspace,
)
from app.llm.generator import LanguageModelError
from app.retrieval.vector_store import VectorStoreError
from app.schemas.chat import ChatRequest, ChatResponse, CitationResponse
from app.schemas.search import SearchResult
from app.services import conversation_service

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/chat", tags=["Chat"])


@router.post("", response_model=ChatResponse)
def chat(data: ChatRequest, current_user: CurrentUser, db: DbSession) -> ChatResponse:
    """Answer a question using only the workspace's documents, and save both.

    With a conversation_id, words like "it" may refer to earlier questions.

    The model runs on this computer, unless the settings choose Gemini. Then
    the question and the best matching passages are sent to Google.
    """
    workspace = get_owned_workspace(data.workspace_id, current_user, db)
    if data.conversation_id is not None:
        conversation = get_owned_conversation(data.conversation_id, current_user, db)
        if conversation.workspace_id != workspace.id:
            raise HTTPException(
                status.HTTP_404_NOT_FOUND, "Conversation not found in this workspace"
            )
    try:
        conversation_id, result = conversation_service.ask(
            db, workspace.id, current_user.id, data.conversation_id, data.question
        )
    except conversation_service.ConversationDeletedError:
        raise HTTPException(
            status.HTTP_404_NOT_FOUND,
            "The conversation or workspace was deleted in the meantime",
        ) from None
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
        conversation_id=conversation_id,
        standalone_question=result.standalone_question,
    )
