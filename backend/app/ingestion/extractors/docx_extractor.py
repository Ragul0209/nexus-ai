import zipfile
from io import BytesIO

from docx import Document
from docx.table import Table

from app.ingestion.extractors.base import ExtractionError, Section

# A DOCX is a ZIP file. A tiny "ZIP bomb" can unpack to many gigabytes.
MAX_UNPACKED_BYTES = 100 * 1024 * 1024


def extract_docx(data: bytes) -> list[Section]:
    try:
        with zipfile.ZipFile(BytesIO(data)) as archive:
            files = archive.infolist()
    except zipfile.BadZipFile as error:
        raise ExtractionError(
            "The file is not a valid DOCX, or it is password-protected."
        ) from error

    if sum(file.file_size for file in files) > MAX_UNPACKED_BYTES:
        raise ExtractionError("The DOCX is too large when unpacked.")

    try:
        blocks = [
            _table_text(block) if isinstance(block, Table) else block.text
            # Paragraphs and tables, in the order they appear.
            for block in Document(BytesIO(data)).iter_inner_content()
        ]
    # A damaged file can fail in many ways inside the library.
    except Exception as error:
        raise ExtractionError("The DOCX is damaged and cannot be read.") from error

    # Word decides page breaks while displaying the file, so there is no
    # reliable page number to store.
    return [Section(text="\n".join(blocks))]


def _table_text(table: Table) -> str:
    """One line per row, for example: name | type | required"""
    lines = []
    for row in table.rows:
        # A merged cell is returned once per column it covers; keep it once.
        cells = {id(cell._tc): cell.text.strip() for cell in row.cells}
        lines.append(" | ".join(cells.values()))
    return "\n".join(lines)
