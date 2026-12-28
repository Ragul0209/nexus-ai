from collections.abc import Sequence

from fastapi import APIRouter, HTTPException, status

from app.core.dependencies import CurrentUser, DbSession, OwnedWorkspace
from app.models import Workspace
from app.schemas.workspace import WorkspaceCreate, WorkspaceResponse
from app.services import workspace_service

router = APIRouter(prefix="/workspaces", tags=["Workspaces"])


@router.post("", response_model=WorkspaceResponse, status_code=status.HTTP_201_CREATED)
def create_workspace(
    data: WorkspaceCreate, current_user: CurrentUser, db: DbSession
) -> Workspace:
    try:
        return workspace_service.create_workspace(
            db, current_user.id, data.name, data.description
        )
    except workspace_service.WorkspaceNameTakenError:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="You already have a workspace with this name",
        ) from None


@router.get("", response_model=list[WorkspaceResponse])
def list_workspaces(current_user: CurrentUser, db: DbSession) -> Sequence[Workspace]:
    return workspace_service.list_workspaces(db, current_user.id)


@router.get("/{workspace_id}", response_model=WorkspaceResponse)
def get_workspace(workspace: OwnedWorkspace) -> Workspace:
    return workspace


@router.delete("/{workspace_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_workspace(workspace: OwnedWorkspace, db: DbSession) -> None:
    workspace_service.delete_workspace(db, workspace)
