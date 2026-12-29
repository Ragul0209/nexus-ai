"""Keyword retrieval: find the chunks that share words with a question."""

import uuid
from collections import OrderedDict
from dataclasses import dataclass, field
from threading import Lock

from sqlalchemy import exists, select
from sqlalchemy.orm import Session

from app.models import Chunk, Document, DocumentVersion
from app.retrieval.bm25 import BM25Index
from app.retrieval.results import RetrievedChunk, load_results

# Indexes kept in memory; the least recently used one is dropped first.
MAX_INDEXES = 8


@dataclass
class _WorkspaceIndex:
    chunk_ids: list[uuid.UUID] = field(default_factory=list)
    version_ids: set[uuid.UUID] = field(default_factory=set)
    words: BM25Index = field(default_factory=BM25Index)


_indexes: OrderedDict[uuid.UUID, _WorkspaceIndex] = OrderedDict()
_lock = Lock()  # so that two requests never build the same index together


def search_keyword(
    db: Session, workspace_id: uuid.UUID, question: str, limit: int
) -> list[RetrievedChunk]:
    """Best first. Callers must check first that the user owns the workspace."""
    index = _get_index(db, workspace_id)
    ranked = [
        (index.chunk_ids[number], score)
        for number, score in index.words.search(question, limit)
    ]
    return load_results(db, workspace_id, ranked, limit)


def _get_index(db: Session, workspace_id: uuid.UUID) -> _WorkspaceIndex:
    """The remembered index, or a new one if the documents have changed.

    A version's chunks never change, so the same versions mean the same text.
    """
    with _lock:
        index = _indexes.get(workspace_id)
        if index is None or index.version_ids != _current_versions(db, workspace_id):
            index = _build_index(db, workspace_id)
            _indexes[workspace_id] = index
        _indexes.move_to_end(workspace_id)
        if len(_indexes) > MAX_INDEXES:
            _indexes.popitem(last=False)
        return index


def _current_versions(db: Session, workspace_id: uuid.UUID) -> set[uuid.UUID]:
    """Only a document's current version has chunks."""
    return set(
        db.scalars(
            select(DocumentVersion.id)
            .join(Document, Document.id == DocumentVersion.document_id)
            .where(
                Document.workspace_id == workspace_id,
                exists().where(Chunk.version_id == DocumentVersion.id),
            )
        )
    )


def _build_index(db: Session, workspace_id: uuid.UUID) -> _WorkspaceIndex:
    index = _WorkspaceIndex()
    rows = db.execute(
        select(Chunk.id, Chunk.version_id, Chunk.content)
        .join(Document, Document.id == Chunk.document_id)
        .where(Document.workspace_id == workspace_id)
        .order_by(Chunk.document_id, Chunk.chunk_index)
        # Read in groups, so that the whole text is never in memory at once.
        .execution_options(yield_per=500)
    )
    for chunk_id, version_id, content in rows:
        index.chunk_ids.append(chunk_id)
        index.version_ids.add(version_id)
        index.words.add(content)
    return index
