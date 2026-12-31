from collections.abc import Sequence
from typing import Annotated

from fastapi import APIRouter, Query, status

from app.core.dependencies import (
    CurrentUser,
    DbSession,
    OwnedConversation,
    OwnedWorkspace,
)
from app.models import Conversation
from app.schemas.conversation import (
    ConversationDetail,
    ConversationRename,
    ConversationResponse,
)
from app.services import conversation_service

# New conversations are made by POST /chat.
router = APIRouter(prefix="/conversations", tags=["Conversations"])


# OwnedWorkspace reads workspace_id from the URL: /conversations?workspace_id=...
@router.get("", response_model=list[ConversationResponse])
def list_conversations(
    workspace: OwnedWorkspace,
    current_user: CurrentUser,
    db: DbSession,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> Sequence[Conversation]:
    return conversation_service.list_conversations(
        db, workspace.id, current_user.id, limit, offset
    )


@router.get("/{conversation_id}", response_model=ConversationDetail)
def get_conversation(conversation: OwnedConversation) -> Conversation:
    return conversation


@router.patch("/{conversation_id}", response_model=ConversationResponse)
def rename_conversation(
    data: ConversationRename, conversation: OwnedConversation, db: DbSession
) -> Conversation:
    conversation_service.rename_conversation(db, conversation, data.title)
    return conversation


@router.delete("/{conversation_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_conversation(conversation: OwnedConversation, db: DbSession) -> None:
    conversation_service.delete_conversation(db, conversation)
