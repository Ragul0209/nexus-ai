from __future__ import annotations

import uuid
from datetime import datetime
from enum import StrEnum

from sqlalchemy import DateTime, ForeignKey, String, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class VersionStatus(StrEnum):
    """How far a file has got."""

    CHUNKED = "chunked"  # saved, and waiting to be indexed
    INDEXING = "indexing"
    INDEXED = "indexed"  # can be searched
    FAILED = "failed"  # can be tried again
    REPLACED = "replaced"  # a newer version exists


class Document(Base):
    """A named document. Its actual files are in document_versions."""

    __tablename__ = "documents"
    __table_args__ = (UniqueConstraint("workspace_id", "file_name"),)

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    # CASCADE: deleting a workspace deletes its documents.
    workspace_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("workspaces.id", ondelete="CASCADE")
    )
    uploaded_by: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT")
    )
    file_name: Mapped[str] = mapped_column(String(255))
    file_type: Mapped[str] = mapped_column(String(10))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    # Newest first, so versions[0] is the current one.
    versions: Mapped[list[DocumentVersion]] = relationship(
        order_by="DocumentVersion.version_number.desc()", passive_deletes=True
    )


class DocumentVersion(Base):
    """One uploaded file."""

    __tablename__ = "document_versions"
    __table_args__ = (UniqueConstraint("document_id", "version_number"),)

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    document_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("documents.id", ondelete="CASCADE")
    )
    version_number: Mapped[int]
    checksum: Mapped[str] = mapped_column(String(64))  # SHA-256
    file_size: Mapped[int]  # bytes
    storage_path: Mapped[str] = mapped_column(String(255))
    status: Mapped[str] = mapped_column(String(20))
    text_page_count: Mapped[int | None]  # pages with text; PDF only
    character_count: Mapped[int]
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
