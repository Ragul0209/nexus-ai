import uuid
from datetime import datetime

from sqlalchemy import DateTime, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class VectorDeletion(Base):
    """A note to delete vectors from Qdrant.

    It is saved in the same transaction that deletes the document or workspace,
    so the vectors are still removed later if Qdrant is not running now.
    There are no foreign keys, because the rows it names no longer exist.
    """

    __tablename__ = "vector_deletions"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    workspace_id: Mapped[uuid.UUID]
    document_id: Mapped[uuid.UUID | None]  # None: the whole workspace
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
