from app.ingestion.extractors.base import ExtractionError, Section


def extract_text_file(data: bytes) -> list[Section]:
    """Read TXT, Markdown and Python files. Python code is never executed."""
    # Windows programs sometimes save UTF-16, marked by these first two bytes.
    is_utf16 = data.startswith((b"\xff\xfe", b"\xfe\xff"))
    try:
        # utf-8-sig is UTF-8 that also removes an invisible marker (BOM).
        text = data.decode("utf-16" if is_utf16 else "utf-8-sig")
    except UnicodeDecodeError as error:
        raise ExtractionError(
            "The file is not readable text. Save it as UTF-8 and try again."
        ) from error

    if "\x00" in text:
        raise ExtractionError("The file contains binary data, not text.")

    # One kind of line ending, without adding or removing lines,
    # so code line numbers stay correct.
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    return [Section(text=text)]
