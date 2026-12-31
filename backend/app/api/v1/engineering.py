import logging

from fastapi import APIRouter, HTTPException, status

from app.core.dependencies import CurrentUser, DbSession, get_owned_workspace
from app.llm.generator import LanguageModelError
from app.retrieval.vector_store import VectorStoreError
from app.schemas.debug import DebugRequest, DebugResponse
from app.services import debug_service

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/engineering", tags=["Engineering"])


@router.post("/debug", response_model=DebugResponse)
def debug(
    data: DebugRequest, current_user: CurrentUser, db: DbSession
) -> DebugResponse:
    """Investigate an error with the help of the workspace's files.

    Nothing is executed. Like /chat, this uses the model on this computer unless
    the settings choose Gemini. Remove passwords and keys from what you paste.
    """
    workspace = get_owned_workspace(data.workspace_id, current_user, db)
    try:
        diagnosis = debug_service.investigate(db, workspace.id, data.problem)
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
    return DebugResponse.from_diagnosis(diagnosis)
