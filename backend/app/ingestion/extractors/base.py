from dataclasses import dataclass


@dataclass(frozen=True)
class Section:
    """A piece of text and where it came from."""

    text: str
    page_number: int | None = None  # only PDFs have real page numbers


class ExtractionError(Exception):
    """The file cannot be read. The message is safe to show to the user."""


class UnsupportedFileTypeError(ExtractionError):
    pass
