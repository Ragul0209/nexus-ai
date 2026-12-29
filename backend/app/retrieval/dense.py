"""Dense retrieval: find the chunks closest in meaning to a question."""

import uuid

from sqlalchemy.orm import Session

from app.retrieval import embeddings, vector_store
from app.retrieval.results import RetrievedChunk, load_results

# Ask Qdrant for a few more than needed, because a deleted or replaced
# document can still have vectors for a moment, and those are skipped.
SPARE_MATCHES = 10


def search_dense(
    db: Session, workspace_id: uuid.UUID, question: str, limit: int
) -> list[RetrievedChunk]:
    """Best first. Callers must check first that the user owns the workspace."""
    matches = vector_store.search_vectors(
        workspace_id, embeddings.embed_query(question), limit + SPARE_MATCHES
    )
    ranked = [(match.chunk_id, match.score) for match in matches]
    return load_results(db, workspace_id, ranked, limit)
