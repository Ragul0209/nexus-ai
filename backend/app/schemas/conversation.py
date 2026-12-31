import uuid
from datetime import datetime
from typing import Annotated

from pydantic import BaseModel, ConfigDict, StringConstraints

from app.models import MessageRole
from app.schemas.chat import CitationResponse


class ConversationRename(BaseModel):
    title: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)
    ]


class ConversationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    workspace_id: uuid.UUID
    title: str
    created_at: datetime
    updated_at: datetime  # when the last question was answered


class MessageResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    role: MessageRole
    content: str
    answered: bool | None  # answers only
    standalone_question: str | None  # how a follow-up question was understood
    # As they were when the question was answered. The document may have changed.
    citations: list[CitationResponse]
    created_at: datetime


class ConversationDetail(ConversationResponse):
    messages: list[MessageResponse]  # oldest first
