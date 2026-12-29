"""Index documents in the background: chunks -> vectors -> Qdrant.

PostgreSQL is the to-do list. A version with status "chunked" is waiting, and
"indexing" was started (perhaps before a restart), so nothing is forgotten when
the app stops. Starting again is safe: saving a vector twice replaces it.

One thread does all the work, for new and deleted documents alike. So vectors
can never be saved after the step that deletes them. This assumes that the app
runs as a single process.
"""

import logging
import uuid
from collections.abc import Callable
from contextlib import AbstractContextManager
from threading import Event, Thread

from sqlalchemy import delete, select, update
from sqlalchemy.orm import Session

from app.db.session import SessionLocal
from app.models import Chunk, Document, DocumentVersion, VectorDeletion, VersionStatus
from app.retrieval import embeddings, vector_store

logger = logging.getLogger(__name__)

# Small, because a question must wait until the current group is embedded.
CHUNKS_PER_STEP = 8
# Look for work this often even if nobody wakes us, to retry after a failure.
CHECK_SECONDS = 60
WAITING = (VersionStatus.CHUNKED, VersionStatus.INDEXING)

SessionFactory = Callable[[], AbstractContextManager[Session]]

_wake = Event()
_stop = Event()


def wake_worker() -> None:
    """Call this after committing new work."""
    _wake.set()


def start_worker() -> Thread:
    _stop.clear()
    thread = Thread(target=_work, name="indexer", daemon=True)
    thread.start()
    return thread


def stop_worker(thread: Thread) -> None:
    """Finish the current group of chunks; the rest continues at next start."""
    _stop.set()
    _wake.set()
    thread.join(timeout=10)


def _work() -> None:
    while not _stop.is_set():
        _wake.clear()  # before looking for work, so no wake-up is missed
        try:
            process_waiting(SessionLocal)
        except Exception:
            # For example PostgreSQL is down. The thread must survive that.
            logger.exception("Indexing stopped; trying again soon")
        _wake.wait(CHECK_SECONDS)


def process_waiting(new_session: SessionFactory) -> None:
    """Do everything that is waiting, oldest first."""
    while not _stop.is_set():
        _delete_queued_vectors(new_session)
        with new_session() as db:
            version_id = db.scalar(
                select(DocumentVersion.id)
                .where(DocumentVersion.status.in_(WAITING))
                .order_by(DocumentVersion.created_at, DocumentVersion.id)
                .limit(1)
            )
        if version_id is None:
            return
        _index_version(new_session, version_id)


def _index_version(new_session: SessionFactory, version_id: uuid.UUID) -> None:
    if not _change_status(new_session, version_id, WAITING, VersionStatus.INDEXING):
        return  # replaced or deleted a moment ago
    try:
        finished = _save_all_vectors(new_session, version_id)
    except Exception:
        logger.exception("Could not index document version %s", version_id)
        result = VersionStatus.FAILED
    else:
        if not finished:
            return  # the app is stopping; the status stays "indexing"
        result = VersionStatus.INDEXED
    # Changes nothing if the version was replaced, deleted or queued again.
    _change_status(new_session, version_id, (VersionStatus.INDEXING,), result)


def _save_all_vectors(new_session: SessionFactory, version_id: uuid.UUID) -> bool:
    """False if the app is stopping before everything is saved."""
    next_index = 0
    document_id = None
    while not _stop.is_set():
        with new_session() as db:
            chunks = db.execute(
                select(Chunk.id, Chunk.content, Document.id, Document.workspace_id)
                .join(Document, Document.id == Chunk.document_id)
                .where(Chunk.version_id == version_id, Chunk.chunk_index >= next_index)
                .order_by(Chunk.chunk_index)
                .limit(CHUNKS_PER_STEP)
            ).all()
        # The database session is closed here: the slow part does not hold it.
        if not chunks:
            if document_id is not None:
                vector_store.delete_document_vectors(
                    document_id, keep_version_id=version_id
                )
            return True
        chunk_ids, texts, document_ids, workspace_ids = zip(*chunks)
        document_id = document_ids[0]
        vector_store.save_vectors(
            workspace_ids[0],
            document_id,
            version_id,
            chunk_ids,
            embeddings.embed_documents(texts),
        )
        next_index += len(chunks)
        # Deletions should not wait until a long document is finished.
        _delete_queued_vectors(new_session)
    return False


def _change_status(
    new_session: SessionFactory,
    version_id: uuid.UUID,
    old: tuple[VersionStatus, ...],
    new: VersionStatus,
) -> bool:
    """False if the version is gone or no longer has one of the old statuses."""
    with new_session() as db:
        result = db.execute(
            update(DocumentVersion)
            .where(DocumentVersion.id == version_id, DocumentVersion.status.in_(old))
            .values(status=new)
        )
        db.commit()
        return result.rowcount == 1


def _delete_queued_vectors(new_session: SessionFactory) -> None:
    with new_session() as db:
        queued = db.execute(
            select(
                VectorDeletion.id,
                VectorDeletion.workspace_id,
                VectorDeletion.document_id,
            )
        ).all()
    for deletion_id, workspace_id, document_id in queued:
        try:
            if document_id is None:
                vector_store.delete_workspace_vectors(workspace_id)
            else:
                vector_store.delete_document_vectors(document_id)
        except vector_store.VectorStoreError:
            logger.warning("Could not delete old vectors; trying again later")
            return
        # Only now is the note removed, so a failure above keeps it.
        with new_session() as db:
            db.execute(delete(VectorDeletion).where(VectorDeletion.id == deletion_id))
            db.commit()
