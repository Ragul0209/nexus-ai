import logging
import time
from typing import Annotated

from fastapi import APIRouter, HTTPException, Query, status

from app.core.dependencies import (
    CurrentUser,
    DbSession,
    OwnedWorkspace,
    get_owned_workspace,
)
from app.retrieval.dense import search_dense
from app.retrieval.hybrid import search_hybrid
from app.retrieval.keyword import search_keyword
from app.retrieval.reranker import search_reranked
from app.retrieval.vector_store import VectorStoreError
from app.schemas.search import (
    SearchHistoryItem,
    SearchMethod,
    SearchRequest,
    SearchResponse,
    SearchResult,
)
from app.services import search_history_service

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/search", tags=["Search"])

SEARCH_METHODS = {
    SearchMethod.DENSE: search_dense,
    SearchMethod.KEYWORD: search_keyword,
    SearchMethod.HYBRID: search_hybrid,
    SearchMethod.RERANKED: search_reranked,
}


# POST, not GET: a question in the URL would end up in the server's logs.
@router.post("", response_model=SearchResponse)
def search(
    data: SearchRequest, current_user: CurrentUser, db: DbSession
) -> SearchResponse:
    """Find passages by meaning ("dense"), by words ("keyword") or both ("hybrid").

    "reranked" reorders the hybrid results with a second model. It is slower.
    The question is saved in your search history.
    """
    # The ID is in the body, so the OwnedWorkspace check is called directly.
    workspace = get_owned_workspace(data.workspace_id, current_user, db)
    search_method = SEARCH_METHODS[data.method]
    started = time.perf_counter()
    try:
        found = search_method(db, workspace.id, data.question, data.limit)
    except VectorStoreError:
        logger.exception("Search failed")
        raise HTTPException(
            status.HTTP_503_SERVICE_UNAVAILABLE,
            "Search is unavailable right now. Try again later, or use keyword search",
        ) from None
    latency_ms = (time.perf_counter() - started) * 1000
    # Before saving: a commit makes SQLAlchemy load every chunk again.
    response = SearchResponse(
        results=[SearchResult.from_retrieved(item) for item in found]
    )
    search_history_service.save_search(
        db,
        workspace.id,
        current_user.id,
        data.question,
        data.method,
        [result.chunk_id for result in response.results],
        latency_ms,
    )
    return response


# OwnedWorkspace reads workspace_id from the URL: /search/history?workspace_id=...
@router.get("/history", response_model=list[SearchHistoryItem])
def list_history(
    workspace: OwnedWorkspace,
    current_user: CurrentUser,
    db: DbSession,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> list[SearchHistoryItem]:
    """Your searches in this workspace, newest first. Chat is not included."""
    logs = search_history_service.list_searches(
        db, workspace.id, current_user.id, limit, offset
    )
    return [SearchHistoryItem.from_log(log) for log in logs]


@router.delete("/history", status_code=status.HTTP_204_NO_CONTENT)
def clear_history(
    workspace: OwnedWorkspace, current_user: CurrentUser, db: DbSession
) -> None:
    search_history_service.clear_searches(db, workspace.id, current_user.id)
