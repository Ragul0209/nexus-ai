import logging

from fastapi import APIRouter, HTTPException, status

from app.code_intelligence.schema_parser import InvalidSqlError
from app.core.dependencies import (
    CurrentUser,
    DbSession,
    get_owned_document,
    get_owned_workspace,
)
from app.llm.generator import LanguageModelError
from app.retrieval.vector_store import VectorStoreError
from app.schemas.debug import DebugRequest, DebugResponse
from app.schemas.explain import ExplainRequest, ExplainResponse
from app.schemas.schema_analysis import SchemaRequest, SchemaResponse
from app.services import debug_service, explain_service, schema_service

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/engineering", tags=["Engineering"])


@router.post("/debug", response_model=DebugResponse)
def debug(
    data: DebugRequest, current_user: CurrentUser, db: DbSession
) -> DebugResponse:
    """Investigate an error with the help of the workspace's files.

    Nothing is executed. Like /chat, this uses the model on this computer unless
    the settings choose Gemini. Remove passwords and keys from what you paste.
    """
    workspace = get_owned_workspace(data.workspace_id, current_user, db)
    try:
        diagnosis = debug_service.investigate(db, workspace.id, data.problem)
    except VectorStoreError:
        logger.exception("Search failed")
        raise HTTPException(
            status.HTTP_503_SERVICE_UNAVAILABLE,
            "Search is unavailable right now. Try again later",
        ) from None
    except LanguageModelError as error:
        raise HTTPException(
            status.HTTP_503_SERVICE_UNAVAILABLE, str(error)
        ) from None
    return DebugResponse.from_diagnosis(diagnosis)


@router.post("/explain-code", response_model=ExplainResponse)
def explain_code(
    data: ExplainRequest, current_user: CurrentUser, db: DbSession
) -> ExplainResponse:
    """Explain a function, class or method of an uploaded Python file.

    GET /documents/{id}/symbols lists what a file contains. Nothing is executed.
    Like /chat, this uses the model on this computer unless the settings choose
    Gemini.
    """
    document = get_owned_document(data.document_id, current_user, db)
    try:
        explanation = explain_service.explain(db, document, data.symbol)
    except explain_service.UnreadableCodeError as error:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT, str(error)
        ) from None
    except explain_service.SymbolNotFoundError:
        raise HTTPException(
            status.HTTP_404_NOT_FOUND, "This file has no function or class with that name"
        ) from None
    except LanguageModelError as error:
        raise HTTPException(
            status.HTTP_503_SERVICE_UNAVAILABLE, str(error)
        ) from None
    return ExplainResponse.from_explanation(explanation)


@router.post("/analyse-schema", response_model=SchemaResponse)
def analyse_schema(data: SchemaRequest, _: CurrentUser) -> SchemaResponse:
    """Find tables, relationships and possible problems in CREATE TABLE statements.

    The SQL is only read: nothing is executed, saved or sent to a database. With
    "describe", the names of tables and columns go to the language model.
    """
    try:
        analysis = schema_service.analyse(data.sql, data.dialect, data.describe)
    except InvalidSqlError as error:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT, str(error)
        ) from None
    except schema_service.NoTablesError:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT,
            "The text has no CREATE TABLE statement",
        ) from None
    return SchemaResponse.from_analysis(analysis)
