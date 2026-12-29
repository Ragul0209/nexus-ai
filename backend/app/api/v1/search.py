import logging

from fastapi import APIRouter, HTTPException, status

from app.core.dependencies import CurrentUser, DbSession, get_owned_workspace
from app.retrieval.dense import search_dense
from app.retrieval.hybrid import search_hybrid
from app.retrieval.keyword import search_keyword
from app.retrieval.reranker import search_reranked
from app.retrieval.vector_store import VectorStoreError
from app.schemas.search import (
    SearchMethod,
    SearchRequest,
    SearchResponse,
    SearchResult,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/search", tags=["Search"])

SEARCH_METHODS = {
    SearchMethod.DENSE: search_dense,
    SearchMethod.KEYWORD: search_keyword,
    SearchMethod.HYBRID: search_hybrid,
    SearchMethod.RERANKED: search_reranked,
}


# POST, although it changes nothing: a question in the URL would end up in logs.
@router.post("", response_model=SearchResponse)
def search(
    data: SearchRequest, current_user: CurrentUser, db: DbSession
) -> SearchResponse:
    """Find passages by meaning ("dense"), by words ("keyword") or both ("hybrid").

    "reranked" reorders the hybrid results with a second model. It is slower.
    """
    # The ID is in the body, so the OwnedWorkspace check is called directly.
    workspace = get_owned_workspace(data.workspace_id, current_user, db)
    search_method = SEARCH_METHODS[data.method]
    try:
        found = search_method(db, workspace.id, data.question, data.limit)
    except VectorStoreError:
        logger.exception("Search failed")
        raise HTTPException(
            status.HTTP_503_SERVICE_UNAVAILABLE,
            "Search is unavailable right now. Try again later, or use keyword search",
        ) from None
    return SearchResponse(
        results=[
            SearchResult(
                score=item.score,
                dense_rank=item.dense_rank,
                keyword_rank=item.keyword_rank,
                hybrid_rank=item.hybrid_rank,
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
