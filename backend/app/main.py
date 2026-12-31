import logging
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, status
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from app.api.v1 import (
    auth,
    chat,
    conversations,
    dashboard,
    documents,
    engineering,
    evaluation,
    search,
    workspaces,
)
from app.core.config import settings
from app.db.session import engine
from app.services import indexing_service

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncGenerator[None, None]:
    """Runs once: the part before yield at startup, the rest at shutdown."""
    if not settings.INDEX_IN_BACKGROUND:
        yield
        return
    worker = indexing_service.start_worker()
    yield
    indexing_service.stop_worker(worker)


app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    description="Enterprise Knowledge and Engineering Intelligence Platform",
    lifespan=lifespan
)

app.include_router(auth.router, prefix="/api/v1")
app.include_router(dashboard.router, prefix="/api/v1")
app.include_router(workspaces.router, prefix="/api/v1")
app.include_router(documents.router, prefix="/api/v1")
app.include_router(search.router, prefix="/api/v1")
app.include_router(chat.router, prefix="/api/v1")
app.include_router(conversations.router, prefix="/api/v1")
app.include_router(engineering.router, prefix="/api/v1")
app.include_router(evaluation.router, prefix="/api/v1")


@app.exception_handler(RequestValidationError)
def validation_error(request: Request, error: RequestValidationError):
    # FastAPI normally repeats the rejected input, which could be a password.
    errors = [
        {key: value for key, value in item.items() if key != "input"}
        for item in error.errors()
    ]
    return JSONResponse(
        status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
        content={"detail": jsonable_encoder(errors)}
    )


@app.get("/")
def root():
    return {
        "message": "Welcome to NEXUS AI",
        "status": "running"
    }


@app.get("/health")
def health_check():
    return {
        "status": "healthy",
        "application": settings.APP_NAME
    }


@app.get("/db-health")
def database_health():
    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))

        return {
            "database": "connected",
            "status": "healthy"
        }

    except SQLAlchemyError:
        # Details go to the server log only, never to the client.
        logger.exception("Database health check failed")
        return JSONResponse(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            content={
                "database": "disconnected",
                "status": "unhealthy"
            }
        )
