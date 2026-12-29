"""Workspace rules. Every query here is limited to one owner."""

import uuid
from collections.abc import Sequence

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import VectorDeletion, Workspace
from app.services import file_storage, indexing_service


class WorkspaceNameTakenError(Exception):
    pass


def create_workspace(
    db: Session, owner_id: uuid.UUID, name: str, description: str | None
) -> Workspace:
    workspace = Workspace(owner_id=owner_id, name=name, description=description)
    db.add(workspace)
    try:
        db.commit()
    except IntegrityError as error:
        db.rollback()
        if error.orig.diag.constraint_name == "uq_workspaces_owner_id_name":
            raise WorkspaceNameTakenError from error
        raise
    return workspace


def list_workspaces(db: Session, owner_id: uuid.UUID) -> Sequence[Workspace]:
    """Newest first. The ID breaks ties, so the order never changes randomly."""
    return db.scalars(
        select(Workspace)
        .where(Workspace.owner_id == owner_id)
        .order_by(Workspace.created_at.desc(), Workspace.id)
    ).all()


def get_owned_workspace(
    db: Session, owner_id: uuid.UUID, workspace_id: uuid.UUID
) -> Workspace | None:
    """None if it does not exist or belongs to someone else."""
    return db.scalar(
        select(Workspace).where(
            Workspace.id == workspace_id, Workspace.owner_id == owner_id
        )
    )


def delete_workspace(db: Session, workspace: Workspace) -> None:
    workspace_id = workspace.id
    db.add(VectorDeletion(workspace_id=workspace_id))
    db.delete(workspace)  # PostgreSQL deletes its documents too (CASCADE)
    db.commit()
    indexing_service.wake_worker()
    # Files go last: if the commit fails, nothing has been lost.
    file_storage.delete_workspace_files(workspace_id)
