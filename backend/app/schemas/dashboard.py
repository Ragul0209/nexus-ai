import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict

from app.services.dashboard_service import ActivityKind


class RecentConversationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    title: str
    updated_at: datetime
    workspace_id: uuid.UUID
    workspace_name: str


class ActivityResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    kind: ActivityKind
    text: str  # the file name or the question
    created_at: datetime
    workspace_id: uuid.UUID
    workspace_name: str
    document_id: uuid.UUID | None  # uploads only


class DashboardResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    workspaces: int
    documents: int
    indexed: int
    waiting: int
    failed: int
    recent_conversations: list[RecentConversationResponse]
    recent_activity: list[ActivityResponse]  # newest first
