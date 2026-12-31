"""Import every model here so that Alembic can see its table."""

from app.models.chunk import Chunk, ChunkType
from app.models.conversation import Conversation, Message, MessageRole
from app.models.document import Document, DocumentVersion, VersionStatus
from app.models.retrieval_log import RetrievalLog
from app.models.user import User
from app.models.vector_deletion import VectorDeletion
from app.models.workspace import Workspace

__all__ = [
    "Chunk",
    "ChunkType",
    "Conversation",
    "Document",
    "DocumentVersion",
    "Message",
    "MessageRole",
    "RetrievalLog",
    "User",
    "VectorDeletion",
    "VersionStatus",
    "Workspace",
]
