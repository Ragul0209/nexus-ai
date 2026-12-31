"""Uploaded files on disk: STORAGE_DIR/<workspace id>/<version id>.

Names come from our own IDs, never from the user, so an upload cannot choose
where it is written. There is no extension, so a stored .py file is never
mistaken for part of this application.
"""

import logging
import shutil
import uuid

from app.core.config import settings

logger = logging.getLogger(__name__)


def save_file(workspace_id: uuid.UUID, version_id: uuid.UUID, data: bytes) -> str:
    """Write the file and return its path relative to STORAGE_DIR."""
    relative_path = f"{workspace_id}/{version_id}"
    path = settings.STORAGE_DIR / relative_path
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    return relative_path


def read_file(relative_path: str) -> bytes:
    return (settings.STORAGE_DIR / relative_path).read_bytes()


def delete_file(relative_path: str) -> None:
    try:
        (settings.STORAGE_DIR / relative_path).unlink(missing_ok=True)
    except OSError:
        # The database is already correct; a leftover file is only wasted space.
        logger.exception("Could not delete stored file %s", relative_path)


def delete_workspace_files(workspace_id: uuid.UUID) -> None:
    folder = settings.STORAGE_DIR / str(workspace_id)
    try:
        if folder.exists():
            shutil.rmtree(folder)
    except OSError:
        logger.exception("Could not delete stored files of workspace %s", workspace_id)
