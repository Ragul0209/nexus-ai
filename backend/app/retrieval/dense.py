"""Dense retrieval: find the chunks closest in meaning to a question."""

import uuid
from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Chunk, Document
from app.retrieval import embeddings, vector_store

# Ask Qdrant for a few more than needed, because a deleted or replaced
# document can still have vectors for a moment, and those are skipped.
SPARE_MATCHES = 10


@dataclass(frozen=True)
class RetrievedChunk:
    chunk: Chunk
    file_name: str
    score: float  # cosine similarity: useful for ordering, not a percentage


def search_dense(
    db: Session, workspace_id: uuid.UUID, question: str, limit: int
) -> list[RetrievedChunk]:
    """Best first. Callers must check first that the user owns the workspace."""
    matches = vector_store.search_vectors(
        workspace_id, embeddings.embed_query(question), limit + SPARE_MATCHES
    )
    # PostgreSQL decides what exists and which workspace it belongs to.
    rows = db.execute(
        select(Chunk, Document.file_name)
        .join(Document, Document.id == Chunk.document_id)
        .where(
            Chunk.id.in_([match.chunk_id for match in matches]),
            Document.workspace_id == workspace_id,
        )
    ).all()
    found = {chunk.id: (chunk, file_name) for chunk, file_name in rows}
    # The rows come back in any order, so follow Qdrant's order again.
    results = [
        RetrievedChunk(*found[match.chunk_id], score=match.score)
        for match in matches
        if match.chunk_id in found
    ]
    return results[:limit]
