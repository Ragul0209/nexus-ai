from collections.abc import Sequence
from typing import Annotated

from fastapi import APIRouter, HTTPException, Query, UploadFile, status

from app.core.config import settings
from app.core.dependencies import (
    CurrentUser,
    DbSession,
    OwnedDocument,
    OwnedWorkspace,
)
from app.ingestion.extractors import ExtractionError, UnsupportedFileTypeError
from app.models import Chunk, Document
from app.schemas.chunk import ChunkResponse
from app.schemas.document import DocumentResponse
from app.schemas.explain import SymbolResponse
from app.services import document_service, explain_service

router = APIRouter(prefix="/documents", tags=["Documents"])


# OwnedWorkspace reads workspace_id from the URL: /documents?workspace_id=...
@router.post(
    "/upload", response_model=DocumentResponse, status_code=status.HTTP_201_CREATED
)
def upload_document(
    workspace: OwnedWorkspace,
    current_user: CurrentUser,
    file: UploadFile,
    db: DbSession,
    folder: Annotated[str, Query(max_length=255)] = "",
) -> Document:
    """folder: where the file is in its project, for example "app/services"."""
    # Read one byte more than allowed: enough to know that it is too large.
    data = file.file.read(settings.MAX_UPLOAD_BYTES + 1)
    if len(data) > settings.MAX_UPLOAD_BYTES:
        limit = settings.MAX_UPLOAD_BYTES // (1024 * 1024)
        raise HTTPException(
            status.HTTP_413_CONTENT_TOO_LARGE, f"The file is larger than {limit} MB"
        )
    try:
        return document_service.upload_document(
            db, workspace.id, current_user.id, file.filename or "", data, folder
        )
    except UnsupportedFileTypeError as error:
        raise HTTPException(
            status.HTTP_415_UNSUPPORTED_MEDIA_TYPE, str(error)
        ) from None
    except ExtractionError as error:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT, str(error)
        ) from None
    except document_service.InvalidFileNameError:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT, "The file or folder name is not valid"
        ) from None
    except document_service.DuplicateContentError as error:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            f"This content is already uploaded as '{error.file_name}'",
        ) from None
    except document_service.WorkspaceDeletedError:
        raise HTTPException(
            status.HTTP_404_NOT_FOUND, "Workspace not found"
        ) from None


@router.get("", response_model=list[DocumentResponse])
def list_documents(workspace: OwnedWorkspace, db: DbSession) -> Sequence[Document]:
    return document_service.list_documents(db, workspace.id)


@router.get("/{document_id}", response_model=DocumentResponse)
def get_document(document: OwnedDocument) -> Document:
    return document


@router.get("/{document_id}/chunks", response_model=list[ChunkResponse])
def list_chunks(
    document: OwnedDocument,
    db: DbSession,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
    offset: Annotated[int, Query(ge=0, le=1_000_000)] = 0,
) -> Sequence[Chunk]:
    """The current version's chunks, in document order."""
    return document_service.list_chunks(db, document.id, limit, offset)


@router.get("/{document_id}/symbols", response_model=list[SymbolResponse])
def list_symbols(document: OwnedDocument, db: DbSession) -> list[SymbolResponse]:
    """The functions, classes and methods of a Python file, in file order."""
    try:
        symbols = explain_service.list_symbols(db, document)
    except explain_service.UnreadableCodeError as error:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT, str(error)
        ) from None
    return [SymbolResponse.model_validate(symbol) for symbol in symbols]


@router.post(
    "/{document_id}/reindex",
    response_model=DocumentResponse,
    status_code=status.HTTP_202_ACCEPTED,
)
def reindex_document(document: OwnedDocument, db: DbSession) -> Document:
    """Index the current version again, for example after it failed."""
    try:
        document_service.reindex_document(db, document)
    except document_service.NothingToIndexError:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            "This document has no chunks. Delete it and upload the file again",
        ) from None
    except document_service.WorkspaceDeletedError:
        raise HTTPException(
            status.HTTP_404_NOT_FOUND, "Document not found"
        ) from None
    return document


@router.delete("/{document_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_document(document: OwnedDocument, db: DbSession) -> None:
    try:
        document_service.delete_document(db, document)
    except document_service.WorkspaceDeletedError:
        raise HTTPException(
            status.HTTP_404_NOT_FOUND, "Document not found"
        ) from None
