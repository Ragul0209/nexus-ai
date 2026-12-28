"""Turn an uploaded file into text. Use extract(); it picks the right reader."""

from collections.abc import Callable
from pathlib import PurePath

from app.ingestion.extractors.base import (
    ExtractionError,
    Section,
    UnsupportedFileTypeError,
)
from app.ingestion.extractors.docx_extractor import extract_docx
from app.ingestion.extractors.pdf_extractor import extract_pdf
from app.ingestion.extractors.text_extractor import extract_text_file

__all__ = ["ExtractionError", "Section", "UnsupportedFileTypeError", "extract"]

EXTRACTORS: dict[str, Callable[[bytes], list[Section]]] = {
    ".pdf": extract_pdf,
    ".docx": extract_docx,
    ".txt": extract_text_file,
    ".md": extract_text_file,
    ".py": extract_text_file,
}


def extract(file_name: str, data: bytes) -> list[Section]:
    """Return the sections that contain text, in their original order."""
    extractor = EXTRACTORS.get(PurePath(file_name).suffix.lower())
    if extractor is None:
        raise UnsupportedFileTypeError(
            f"Unsupported file type. Use one of: {', '.join(EXTRACTORS)}"
        )
    if not data:
        raise ExtractionError("The file is empty.")

    # Blank pages are dropped, but the others keep their real page numbers.
    sections = [section for section in extractor(data) if section.text.strip()]
    if not sections:
        raise ExtractionError(
            "No text was found. Scanned documents are not supported."
        )
    return sections
