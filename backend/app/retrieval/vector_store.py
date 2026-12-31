"""Save, search and delete vectors in Qdrant.

Qdrant holds only vectors and IDs. The text stays in PostgreSQL: a vector has
the same ID as its chunk, so a search result leads back to the chunk's row.
"""

from __future__ import annotations

import uuid
from collections.abc import Generator, Sequence
from contextlib import contextmanager
from dataclasses import dataclass
from functools import lru_cache
from typing import TYPE_CHECKING

from qdrant_client import QdrantClient, models
from qdrant_client.http.exceptions import ApiException, UnexpectedResponse

from app.core.config import settings
from app.retrieval.embeddings import VECTOR_SIZE

if TYPE_CHECKING:
    import numpy as np

TIMEOUT_SECONDS = 10


class VectorStoreError(Exception):
    """Qdrant could not be reached, or it refused the request."""


@dataclass(frozen=True)
class VectorMatch:
    chunk_id: uuid.UUID
    score: float  # cosine similarity: closer to 1 means more similar


def save_vectors(
    workspace_id: uuid.UUID,
    document_id: uuid.UUID,
    version_id: uuid.UUID,
    chunk_ids: Sequence[uuid.UUID],
    vectors: np.ndarray,
) -> None:
    """Save one vector per chunk. Saving the same chunks again replaces them."""
    if len(chunk_ids) != len(vectors):
        raise ValueError("Each chunk needs exactly one vector")
    if not chunk_ids:
        return
    payload = {
        "workspace_id": str(workspace_id),
        "document_id": str(document_id),
        "version_id": str(version_id),
    }
    with _qdrant_errors():
        _client().upsert(
            _collection(),
            points=[
                models.PointStruct(
                    id=str(chunk_id), vector=vector.tolist(), payload=payload
                )
                for chunk_id, vector in zip(chunk_ids, vectors)
            ],
            wait=True,  # return only when the vectors can be searched
        )


def search_vectors(
    workspace_id: uuid.UUID, query_vector: np.ndarray, limit: int = 20
) -> list[VectorMatch]:
    """The most similar chunks of one workspace, best first.

    The workspace is required, so no caller can search everyone's documents.
    Callers must check first that the user owns it.
    """
    with _qdrant_errors():
        result = _client().query_points(
            _collection(),
            query=query_vector.tolist(),
            query_filter=_where("workspace_id", workspace_id),
            limit=limit,
            with_payload=False,
        )
    return [
        VectorMatch(chunk_id=uuid.UUID(str(point.id)), score=point.score)
        for point in result.points
    ]


def delete_document_vectors(
    document_id: uuid.UUID, keep_version_id: uuid.UUID | None = None
) -> None:
    """Delete a document's vectors, or only those of its other versions."""
    selection = _where("document_id", document_id)
    if keep_version_id is not None:
        selection.must_not = [_equals("version_id", keep_version_id)]
    _delete(selection)


def delete_workspace_vectors(workspace_id: uuid.UUID) -> None:
    _delete(_where("workspace_id", workspace_id))


def delete_collection(name: str) -> None:
    """Delete all vectors of all workspaces in it. Only for benchmark runs."""
    with _qdrant_errors():
        _client().delete_collection(name)
    _prepare_collection.cache_clear()  # it must be created again before use


def _delete(selection: models.Filter) -> None:
    with _qdrant_errors():
        _client().delete(
            _collection(),
            points_selector=models.FilterSelector(filter=selection),
            wait=True,
        )


def _equals(field: str, value: uuid.UUID) -> models.FieldCondition:
    return models.FieldCondition(
        key=field, match=models.MatchValue(value=str(value))
    )


def _where(field: str, value: uuid.UUID) -> models.Filter:
    return models.Filter(must=[_equals(field, value)])


@lru_cache(maxsize=1)
def _client() -> QdrantClient:
    # Both versions are pinned, so the client need not compare them.
    return QdrantClient(
        url=settings.QDRANT_URL, timeout=TIMEOUT_SECONDS, check_compatibility=False
    )


def _collection() -> str:
    """The collection's name, after making sure that it exists."""
    _prepare_collection(settings.QDRANT_COLLECTION)
    return settings.QDRANT_COLLECTION


@lru_cache  # runs once per name; a failure is not remembered, so it retries
def _prepare_collection(name: str) -> None:
    """Create the collection (Qdrant's word for a table) if it is missing."""
    client = _client()
    if not client.collection_exists(name):
        try:
            client.create_collection(
                name,
                vectors_config=models.VectorParams(
                    size=VECTOR_SIZE, distance=models.Distance.COSINE
                ),
            )
        except UnexpectedResponse as error:
            if error.status_code != 409:  # 409: another request created it first
                raise
    # Indexes make filtering fast. Creating one that exists changes nothing.
    for field in ("workspace_id", "document_id"):
        client.create_payload_index(
            name, field, field_schema=models.PayloadSchemaType.UUID, wait=True
        )


@contextmanager
def _qdrant_errors() -> Generator[None, None, None]:
    """Turn the library's errors into ours, so callers handle only one kind."""
    try:
        yield
    except ApiException as error:
        raise VectorStoreError("Qdrant request failed") from error
