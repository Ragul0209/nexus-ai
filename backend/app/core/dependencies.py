"""Shared FastAPI dependencies."""

import uuid
from typing import Annotated

from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session

from app.core.security import InvalidTokenError, read_access_token
from app.db.session import get_db
from app.models import Conversation, Document, User, Workspace
from app.services import conversation_service, document_service, workspace_service

# Reads "Authorization: Bearer <token>"; answers 401 if it is missing.
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/v1/auth/login")

DbSession = Annotated[Session, Depends(get_db)]


def get_current_user(
    token: Annotated[str, Depends(oauth2_scheme)], db: DbSession
) -> User:
    unauthorized = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Invalid or expired token",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        user_id = read_access_token(token)
    except InvalidTokenError:
        raise unauthorized from None

    user = db.get(User, user_id)
    if user is None:  # the account was deleted after the token was issued
        raise unauthorized
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]


def get_owned_workspace(
    workspace_id: uuid.UUID, current_user: CurrentUser, db: DbSession
) -> Workspace:
    """The one place that decides whether a user may open a workspace."""
    workspace = workspace_service.get_owned_workspace(
        db, current_user.id, workspace_id
    )
    if workspace is None:
        # Same answer for "not yours" and "does not exist": 403 would
        # confirm that somebody else's workspace is there.
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Workspace not found"
        )
    return workspace


OwnedWorkspace = Annotated[Workspace, Depends(get_owned_workspace)]


def get_owned_document(
    document_id: uuid.UUID, current_user: CurrentUser, db: DbSession
) -> Document:
    """Like get_owned_workspace: 404 for both "not yours" and "missing"."""
    document = document_service.get_owned_document(db, current_user.id, document_id)
    if document is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Document not found"
        )
    return document


OwnedDocument = Annotated[Document, Depends(get_owned_document)]


def get_owned_conversation(
    conversation_id: uuid.UUID, current_user: CurrentUser, db: DbSession
) -> Conversation:
    """Like get_owned_workspace: 404 for both "not yours" and "missing"."""
    conversation = conversation_service.get_owned_conversation(
        db, current_user.id, conversation_id
    )
    if conversation is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Conversation not found"
        )
    return conversation


OwnedConversation = Annotated[Conversation, Depends(get_owned_conversation)]
