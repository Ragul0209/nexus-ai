import logging

from fastapi import APIRouter, HTTPException, status

from app.core.dependencies import CurrentUser, DbSession, get_owned_workspace
from app.retrieval.dense import search_dense
from app.retrieval.vector_store import VectorStoreError
from app.schemas.search import SearchRequest, SearchResponse, SearchResult

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/search", tags=["Search"])


# POST, although it changes nothing: a question in the URL would end up in logs.
@router.post("", response_model=SearchResponse)
def search(
    data: SearchRequest, current_user: CurrentUser, db: DbSession
) -> SearchResponse:
    """Find the passages closest in meaning to a question."""
    # The ID is in the body, so the OwnedWorkspace check is called directly.
    workspace = get_owned_workspace(data.workspace_id, current_user, db)
    try:
        found = search_dense(db, workspace.id, data.question, data.limit)
    except VectorStoreError:
        logger.exception("Search failed")
        raise HTTPException(
            status.HTTP_503_SERVICE_UNAVAILABLE,
            "Search is unavailable right now. Please try again later",
        ) from None
    return SearchResponse(
        results=[
            SearchResult(
                score=item.score,
                file_name=item.file_name,
                page_number=item.chunk.page_number,
                start_line=item.chunk.start_line,
                end_line=item.chunk.end_line,
                content=item.chunk.content,
                chunk_id=item.chunk.id,
                document_id=item.chunk.document_id,
            )
            for item in found
        ]
    )
