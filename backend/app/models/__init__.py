"""Import every model here so that Alembic can see its table."""

from app.models.chunk import Chunk, ChunkType
from app.models.document import Document, DocumentVersion, VersionStatus
from app.models.user import User
from app.models.workspace import Workspace

__all__ = [
    "Chunk",
    "ChunkType",
    "Document",
    "DocumentVersion",
    "User",
    "VersionStatus",
    "Workspace",
]
