"""Hybrid retrieval: search by meaning and by keywords, then merge with RRF."""

import uuid
from dataclasses import replace

from sqlalchemy.orm import Session

from app.retrieval.dense import search_dense
from app.retrieval.fusion import fuse_rankings
from app.retrieval.keyword import search_keyword
from app.retrieval.results import RetrievedChunk

# How many results each method contributes. More than the user asks for, because
# a chunk that is only tenth in both lists can still be the best one overall.
CANDIDATES = 20


def search_hybrid(
    db: Session, workspace_id: uuid.UUID, question: str, limit: int
) -> list[RetrievedChunk]:
    """Best first. Callers must check first that the user owns the workspace."""
    candidates = max(limit, CANDIDATES)
    dense = search_dense(db, workspace_id, question, candidates)
    keyword = search_keyword(db, workspace_id, question, candidates)

    dense_ids = [result.chunk.id for result in dense]
    keyword_ids = [result.chunk.id for result in keyword]
    dense_ranks = {id_: rank for rank, id_ in enumerate(dense_ids, start=1)}
    keyword_ranks = {id_: rank for rank, id_ in enumerate(keyword_ids, start=1)}
    # A chunk found by both methods is in here once.
    found = {result.chunk.id: result for result in [*dense, *keyword]}
    return [
        replace(
            found[chunk_id],
            score=points,
            dense_rank=dense_ranks.get(chunk_id),
            keyword_rank=keyword_ranks.get(chunk_id),
        )
        for chunk_id, points in fuse_rankings([dense_ids, keyword_ids])[:limit]
    ]
