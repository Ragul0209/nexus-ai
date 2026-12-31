"""Document rules. Callers must check workspace ownership first."""

import hashlib
import uuid
from collections.abc import Sequence
from pathlib import PurePath

from sqlalchemy import delete, func, insert, select, update
from sqlalchemy.orm import Session, selectinload

from app.ingestion.chunker import TextChunk
from app.ingestion.pipeline import process_file
from app.models import (
    Chunk,
    ChunkType,
    Document,
    DocumentVersion,
    VectorDeletion,
    VersionStatus,
    Workspace,
)
from app.services import file_storage, indexing_service


class InvalidFileNameError(Exception):
    pass


class DuplicateContentError(Exception):
    def __init__(self, file_name: str) -> None:
        super().__init__(file_name)
        self.file_name = file_name


class WorkspaceDeletedError(Exception):
    pass


class NothingToIndexError(Exception):
    pass


def upload_document(
    db: Session,
    workspace_id: uuid.UUID,
    user_id: uuid.UUID,
    file_name: str,
    data: bytes,
    folder: str = "",
) -> Document:
    """Store a new document, or a new version if the name already exists.

    With a folder, the name is "folder/file". It is only a label: the file on
    disk is always stored under our own IDs.
    """
    file_name = join_folder(folder, clean_file_name(file_name))
    # The slow part comes first, so the lock below is held only briefly.
    processed = process_file(file_name, data)  # raises ExtractionError
    checksum = hashlib.sha256(data).hexdigest()

    _lock_workspace(db, workspace_id)
    duplicate = _find_current_content(db, workspace_id, checksum)
    if duplicate is not None:
        raise DuplicateContentError(duplicate)

    document = db.scalar(
        select(Document).where(
            Document.workspace_id == workspace_id, Document.file_name == file_name
        )
    )
    if document is None:
        document = Document(
            id=uuid.uuid4(),
            workspace_id=workspace_id,
            uploaded_by=user_id,
            file_name=file_name,
            file_type=PurePath(file_name).suffix.lower().removeprefix("."),
        )
        db.add(document)
        db.flush()  # insert it now, because the version refers to it

    latest = db.scalar(
        select(func.max(DocumentVersion.version_number)).where(
            DocumentVersion.document_id == document.id
        )
    )
    version_id = uuid.uuid4()
    storage_path = file_storage.save_file(workspace_id, version_id, data)
    try:
        db.add(
            DocumentVersion(
                id=version_id,
                document_id=document.id,
                version_number=(latest or 0) + 1,
                checksum=checksum,
                file_size=len(data),
                storage_path=storage_path,
                status=VersionStatus.CHUNKED,
                text_page_count=processed.text_page_count,
                character_count=processed.character_count,
            )
        )
        db.flush()  # insert it now, because the chunks refer to it
        db.execute(
            update(DocumentVersion)
            .where(
                DocumentVersion.document_id == document.id,
                DocumentVersion.id != version_id,
            )
            .values(status=VersionStatus.REPLACED)
        )
        _replace_chunks(db, document, version_id, processed.chunks)
        db.commit()
    except Exception:
        db.rollback()
        file_storage.delete_file(storage_path)
        raise
    indexing_service.wake_worker()
    return document


def reindex_document(db: Session, document: Document) -> None:
    """Make the vectors again, for example after indexing failed."""
    _lock_workspace(db, document.workspace_id)
    # Only the current version has chunks.
    version_id = db.scalar(
        select(Chunk.version_id).where(Chunk.document_id == document.id).limit(1)
    )
    if version_id is None:
        raise NothingToIndexError
    db.execute(
        update(DocumentVersion)
        .where(DocumentVersion.id == version_id)
        .values(status=VersionStatus.CHUNKED)
    )
    db.commit()
    indexing_service.wake_worker()


def list_documents(db: Session, workspace_id: uuid.UUID) -> Sequence[Document]:
    return db.scalars(
        select(Document)
        .where(Document.workspace_id == workspace_id)
        .order_by(Document.created_at.desc(), Document.id)
        # Load all versions in one extra query, not one query per document.
        .options(selectinload(Document.versions))
    ).all()


def list_chunks(
    db: Session, document_id: uuid.UUID, limit: int, offset: int
) -> Sequence[Chunk]:
    return db.scalars(
        select(Chunk)
        .where(Chunk.document_id == document_id)
        .order_by(Chunk.chunk_index)
        .limit(limit)
        .offset(offset)
    ).all()


def get_owned_document(
    db: Session, owner_id: uuid.UUID, document_id: uuid.UUID
) -> Document | None:
    """None if it does not exist or is in someone else's workspace."""
    return db.scalar(
        select(Document)
        .join(Workspace, Workspace.id == Document.workspace_id)
        .where(Document.id == document_id, Workspace.owner_id == owner_id)
    )


def delete_document(db: Session, document: Document) -> None:
    # The lock stops a new version from arriving between these steps.
    _lock_workspace(db, document.workspace_id)
    paths = db.scalars(
        select(DocumentVersion.storage_path).where(
            DocumentVersion.document_id == document.id
        )
    ).all()
    db.add(VectorDeletion(workspace_id=document.workspace_id, document_id=document.id))
    db.delete(document)  # PostgreSQL deletes its versions and chunks (CASCADE)
    db.commit()
    indexing_service.wake_worker()
    # Files go last: if the commit fails, nothing has been lost.
    for path in paths:
        file_storage.delete_file(path)


def clean_file_name(file_name: str) -> str:
    """Keep only the last part: "../../notes.txt" becomes "notes.txt"."""
    name = file_name.replace("\\", "/").rsplit("/", maxsplit=1)[-1].strip()
    if not name or len(name) > 255 or not name.isprintable():
        raise InvalidFileNameError
    return name


def join_folder(folder: str, file_name: str) -> str:
    """Code projects have many files with one name, such as __init__.py."""
    parts = [part.strip() for part in folder.replace("\\", "/").split("/")]
    parts = [part for part in parts if part not in ("", ".")]
    path = "/".join([*parts, file_name])
    if ".." in parts or len(path) > 255 or not path.isprintable():
        raise InvalidFileNameError
    return path


def _lock_workspace(db: Session, workspace_id: uuid.UUID) -> None:
    """Make changes to one workspace's documents take turns until commit."""
    found = db.scalar(
        select(Workspace.id).where(Workspace.id == workspace_id).with_for_update()
    )
    if found is None:
        raise WorkspaceDeletedError


def _replace_chunks(
    db: Session,
    document: Document,
    version_id: uuid.UUID,
    chunks: Sequence[TextChunk],
) -> None:
    """Keep chunks for the current version only, so search never finds old text."""
    db.execute(delete(Chunk).where(Chunk.document_id == document.id))
    chunk_type = ChunkType.CODE if document.file_type == "py" else ChunkType.TEXT
    db.execute(
        insert(Chunk),
        [
            {
                "document_id": document.id,
                "version_id": version_id,
                "chunk_index": index,
                "chunk_type": chunk_type,
                "content": chunk.text,
                "token_count": chunk.token_count,
                "page_number": chunk.page_number,
                "start_line": chunk.start_line,
                "end_line": chunk.end_line,
                "symbol": chunk.symbol,
            }
            for index, chunk in enumerate(chunks)
        ],
    )


def _find_current_content(
    db: Session, workspace_id: uuid.UUID, checksum: str
) -> str | None:
    """Name of the document whose current version has exactly this content."""
    current_version = (
        select(func.max(DocumentVersion.version_number))
        .where(DocumentVersion.document_id == Document.id)
        .correlate(Document)
        .scalar_subquery()
    )
    return db.scalar(
        select(Document.file_name)
        .join(DocumentVersion, DocumentVersion.document_id == Document.id)
        .where(
            Document.workspace_id == workspace_id,
            DocumentVersion.checksum == checksum,
            DocumentVersion.version_number == current_version,
        )
        .limit(1)
    )
