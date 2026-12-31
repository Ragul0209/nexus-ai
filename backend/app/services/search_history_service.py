"""The searches of each user. Callers must check workspace ownership first."""

import logging
import uuid
from collections.abc import Sequence

from sqlalchemy import delete, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.models import RetrievalLog

logger = logging.getLogger(__name__)


def save_search(
    db: Session,
    workspace_id: uuid.UUID,
    user_id: uuid.UUID,
    query: str,
    method: str,
    chunk_ids: Sequence[uuid.UUID],
    latency_ms: float,
) -> None:
    """If this fails, the user should still get the search results."""
    db.add(
        RetrievalLog(
            workspace_id=workspace_id,
            user_id=user_id,
            query=query,
            retrieval_method=method,
            retrieved_chunk_ids=list(chunk_ids),
            latency_ms=latency_ms,
        )
    )
    try:
        db.commit()
    except SQLAlchemyError as error:
        db.rollback()
        # Only the kind of error: its full text would contain the question.
        logger.error("Could not save a search: %s", type(error).__name__)


def list_searches(
    db: Session, workspace_id: uuid.UUID, user_id: uuid.UUID, limit: int, offset: int
) -> Sequence[RetrievalLog]:
    """Newest first."""
    return db.scalars(
        select(RetrievalLog)
        .where(
            RetrievalLog.workspace_id == workspace_id, RetrievalLog.user_id == user_id
        )
        .order_by(RetrievalLog.created_at.desc(), RetrievalLog.id)
        .limit(limit)
        .offset(offset)
    ).all()


def clear_searches(db: Session, workspace_id: uuid.UUID, user_id: uuid.UUID) -> None:
    db.execute(
        delete(RetrievalLog).where(
            RetrievalLog.workspace_id == workspace_id, RetrievalLog.user_id == user_id
        )
    )
    db.commit()
