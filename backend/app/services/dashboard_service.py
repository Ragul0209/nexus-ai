"""Numbers and recent work for the home page. Every query is limited to one user."""

import uuid
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import (
    Conversation,
    Document,
    DocumentVersion,
    RetrievalLog,
    VersionStatus,
    Workspace,
)

RECENT_CONVERSATIONS = 5
RECENT_ACTIVITIES = 8


class ActivityKind(StrEnum):
    UPLOAD = "upload"
    SEARCH = "search"


@dataclass(frozen=True)
class RecentConversation:
    id: uuid.UUID
    title: str
    updated_at: datetime
    workspace_id: uuid.UUID
    workspace_name: str


@dataclass(frozen=True)
class Activity:
    kind: ActivityKind
    text: str  # the file name or the question
    created_at: datetime
    workspace_id: uuid.UUID
    workspace_name: str
    document_id: uuid.UUID | None  # uploads only


@dataclass(frozen=True)
class Dashboard:
    workspaces: int
    documents: int
    indexed: int  # can be searched by meaning
    waiting: int  # to be indexed, or being indexed right now
    failed: int
    recent_conversations: Sequence[RecentConversation]
    recent_activity: Sequence[Activity]  # newest first


def load_dashboard(db: Session, user_id: uuid.UUID) -> Dashboard:
    workspaces = db.scalar(
        select(func.count()).select_from(Workspace).where(Workspace.owner_id == user_id)
    )
    # Every document has exactly one version that is not replaced.
    rows = db.execute(
        select(DocumentVersion.status, func.count())
        .join(Document, DocumentVersion.document_id == Document.id)
        .join(Workspace, Document.workspace_id == Workspace.id)
        .where(
            Workspace.owner_id == user_id,
            DocumentVersion.status != VersionStatus.REPLACED,
        )
        .group_by(DocumentVersion.status)
    )
    by_status = {status: count for status, count in rows}
    return Dashboard(
        workspaces=workspaces or 0,
        documents=sum(by_status.values()),
        indexed=by_status.get(VersionStatus.INDEXED, 0),
        waiting=by_status.get(VersionStatus.CHUNKED, 0)
        + by_status.get(VersionStatus.INDEXING, 0),
        failed=by_status.get(VersionStatus.FAILED, 0),
        recent_conversations=_recent_conversations(db, user_id),
        recent_activity=_recent_activity(db, user_id),
    )


def _recent_conversations(db: Session, user_id: uuid.UUID) -> list[RecentConversation]:
    rows = db.execute(
        select(Conversation, Workspace.name)
        .join(Workspace, Conversation.workspace_id == Workspace.id)
        .where(Workspace.owner_id == user_id, Conversation.user_id == user_id)
        .order_by(Conversation.updated_at.desc(), Conversation.id)
        .limit(RECENT_CONVERSATIONS)
    )
    return [
        RecentConversation(
            item.id, item.title, item.updated_at, item.workspace_id, workspace_name
        )
        for item, workspace_name in rows
    ]


def _recent_activity(db: Session, user_id: uuid.UUID) -> list[Activity]:
    uploads = db.execute(
        select(
            Document.file_name,
            DocumentVersion.created_at,
            Workspace.id,
            Workspace.name,
            Document.id,
        )
        .join(Document, DocumentVersion.document_id == Document.id)
        .join(Workspace, Document.workspace_id == Workspace.id)
        .where(Workspace.owner_id == user_id)
        .order_by(DocumentVersion.created_at.desc(), DocumentVersion.id)
        .limit(RECENT_ACTIVITIES)
    )
    searches = db.execute(
        select(
            RetrievalLog.query, RetrievalLog.created_at, Workspace.id, Workspace.name
        )
        .join(Workspace, RetrievalLog.workspace_id == Workspace.id)
        .where(Workspace.owner_id == user_id, RetrievalLog.user_id == user_id)
        .order_by(RetrievalLog.created_at.desc(), RetrievalLog.id)
        .limit(RECENT_ACTIVITIES)
    )
    # The newest 8 of both together are always among the newest 8 of each.
    activities = [Activity(ActivityKind.UPLOAD, *row) for row in uploads]
    activities += [Activity(ActivityKind.SEARCH, *row, None) for row in searches]
    activities.sort(key=lambda item: item.created_at, reverse=True)
    return activities[:RECENT_ACTIVITIES]
