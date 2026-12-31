import uuid
from enum import StrEnum

from sqlalchemy import ForeignKey, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class ChunkType(StrEnum):
    TEXT = "text"
    CODE = "code"


class Chunk(Base):
    """A searchable piece of a document's current version."""

    __tablename__ = "chunks"
    __table_args__ = (UniqueConstraint("version_id", "chunk_index"),)

    # Also becomes the ID of this chunk's vector in Qdrant.
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    document_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("documents.id", ondelete="CASCADE"), index=True
    )
    version_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("document_versions.id", ondelete="CASCADE")
    )
    chunk_index: Mapped[int]  # position in the document, from 0
    chunk_type: Mapped[str] = mapped_column(String(10))
    content: Mapped[str] = mapped_column(Text)
    token_count: Mapped[int]
    page_number: Mapped[int | None]  # PDF only
    start_line: Mapped[int | None]  # TXT, Markdown and Python only
    end_line: Mapped[int | None]
    # Python only: "function", "Class" or "Class.method".
    symbol: Mapped[str | None] = mapped_column(Text)
