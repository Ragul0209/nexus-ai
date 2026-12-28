import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict


class DocumentVersionResponse(BaseModel):
    """storage_path is deliberately not here: clients never need it."""

    model_config = ConfigDict(from_attributes=True)

    version_number: int
    status: str
    file_size: int
    text_page_count: int | None
    character_count: int
    created_at: datetime


class DocumentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    workspace_id: uuid.UUID
    file_name: str
    file_type: str
    created_at: datetime
    versions: list[DocumentVersionResponse]  # newest first
