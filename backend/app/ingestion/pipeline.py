"""From an uploaded file to chunks: extract, clean, split. No database."""

from dataclasses import dataclass
from pathlib import PurePath

from app.code_intelligence.python_splitter import chunk_python
from app.ingestion.chunker import TextChunk, chunk_sections
from app.ingestion.cleaner import clean_extracted_text
from app.ingestion.extractors import ExtractionError, Section, extract

# In these formats line breaks belong to the layout, not to the content.
FORMATS_WITHOUT_LINES = {".pdf", ".docx"}


@dataclass(frozen=True)
class ProcessedFile:
    chunks: list[TextChunk]
    text_page_count: int | None  # pages with text; PDF only
    character_count: int


def process_file(file_name: str, data: bytes) -> ProcessedFile:
    """Raise ExtractionError if the file cannot be used."""
    sections = extract(file_name, data)
    suffix = PurePath(file_name).suffix.lower()
    keep_lines = suffix not in FORMATS_WITHOUT_LINES
    if not keep_lines:
        sections = [
            Section(clean_extracted_text(section.text), section.page_number)
            for section in sections
        ]

    # A Python file is one section. Split it by functions and classes if possible.
    chunks = chunk_python(sections[0].text) if suffix == ".py" else None
    if chunks is None:
        chunks = chunk_sections(sections, keep_lines=keep_lines)
    if not chunks:
        raise ExtractionError("No readable text was found.")

    pages = {chunk.page_number for chunk in chunks} - {None}
    return ProcessedFile(
        chunks=chunks,
        text_page_count=len(pages) or None,
        character_count=sum(len(section.text) for section in sections),
    )
