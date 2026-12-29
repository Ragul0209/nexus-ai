"""The last step of every search method: load the text of the chunks it chose."""

import uuid
from collections.abc import Sequence
from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Chunk, Document


@dataclass(frozen=True)
class RetrievedChunk:
    chunk: Chunk
    file_name: str
    score: float  # for ordering only; each search method has its own scale
    # Positions in the two lists that hybrid search merged; None if not in one.
    dense_rank: int | None = None
    keyword_rank: int | None = None
    # Position before reranking; None if there was no reranking.
    hybrid_rank: int | None = None


def load_results(
    db: Session,
    workspace_id: uuid.UUID,
    ranked: Sequence[tuple[uuid.UUID, float]],
    limit: int,
) -> list[RetrievedChunk]:
    """Turn (chunk ID, score) pairs into results, in the same order.

    PostgreSQL decides what exists and which workspace it belongs to, so
    anything deleted or from another workspace is left out.
    """
    rows = db.execute(
        select(Chunk, Document.file_name)
        .join(Document, Document.id == Chunk.document_id)
        .where(
            Chunk.id.in_([chunk_id for chunk_id, _ in ranked]),
            Document.workspace_id == workspace_id,
        )
    ).all()
    found = {chunk.id: (chunk, file_name) for chunk, file_name in rows}
    # The rows come back in any order, so follow the ranking again.
    results = [
        RetrievedChunk(*found[chunk_id], score=score)
        for chunk_id, score in ranked
        if chunk_id in found
    ]
    return results[:limit]
