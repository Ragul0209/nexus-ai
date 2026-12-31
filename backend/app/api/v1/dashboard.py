from fastapi import APIRouter

from app.core.dependencies import CurrentUser, DbSession
from app.schemas.dashboard import DashboardResponse
from app.services import dashboard_service
from app.services.dashboard_service import Dashboard

router = APIRouter(prefix="/dashboard", tags=["Dashboard"])


@router.get("", response_model=DashboardResponse)
def get_dashboard(current_user: CurrentUser, db: DbSession) -> Dashboard:
    """Numbers and recent work from all workspaces of the logged-in user."""
    return dashboard_service.load_dashboard(db, current_user.id)
