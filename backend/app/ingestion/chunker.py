"""Split text into overlapping chunks that remember where they came from."""

import re
from array import array
from bisect import bisect_left
from collections.abc import Iterator
from dataclasses import dataclass

from app.ingestion.extractors.base import Section
from app.ingestion.tokenizer import find_tokens

# The embedding model reads 512 tokens, 2 of which it adds itself.
# All of these are starting values, to be compared in the evaluation phase.
MAX_TOKENS = 450
MIN_TOKENS = 300  # never cut earlier than this just to find a nicer place
MAX_OVERLAP = 80
MIN_OVERLAP = 40

BLANK_LINE = re.compile(r"\n\s*\n")


@dataclass(frozen=True)
class TextChunk:
    text: str  # an exact copy of part of the section, so it can be quoted
    token_count: int
    page_number: int | None
    start_line: int | None
    end_line: int | None
    symbol: str | None = None  # function, class or method; Python only


def chunk_sections(sections: list[Section], *, keep_lines: bool) -> list[TextChunk]:
    """Split every section separately, so a chunk never crosses two pages.

    keep_lines: record line numbers. Only for files that really have lines
    (TXT, Markdown, Python), not for PDF and DOCX.
    """
    return [
        chunk for section in sections for chunk in _chunk_section(section, keep_lines)
    ]


def _chunk_section(section: Section, keep_lines: bool) -> Iterator[TextChunk]:
    text = section.text
    starts, ends = find_tokens(text)
    line_breaks = [match.start() for match in re.finditer("\n", text)]

    for first, stop in _token_ranges(text, starts, ends):
        start, end = starts[first], ends[stop - 1]
        # Keep the indentation of the first line; it matters in Python.
        line = bisect_left(line_breaks, start)
        line_start = line_breaks[line - 1] + 1 if line > 0 else 0
        if first == 0 or ends[first - 1] <= line_start:
            start = line_start  # nothing but spaces comes before it
        yield TextChunk(
            text=text[start:end],
            token_count=stop - first,
            page_number=section.page_number,
            # Line number = how many line breaks come before, plus one.
            start_line=bisect_left(line_breaks, start) + 1 if keep_lines else None,
            end_line=bisect_left(line_breaks, end) + 1 if keep_lines else None,
        )


def _token_ranges(
    text: str, starts: array, ends: array
) -> Iterator[tuple[int, int]]:
    """Yield (first token, token after the last) for each chunk."""

    def quality(token: int) -> int:
        """How good it is to cut just before this token."""
        gap = text[ends[token - 1] : starts[token]]
        if BLANK_LINE.search(gap):
            return 4  # between paragraphs
        if "\n" in gap:
            return 3  # between lines
        if gap and text[ends[token - 1] - 1] in ".!?":
            return 2  # between sentences
        if gap:
            return 1  # between words
        return 0  # inside a word or name

    total = len(starts)
    first = 0
    while total - first > MAX_TOKENS:
        # The best cut; if several are equally good, the latest one.
        cut = max(
            range(first + MIN_TOKENS, first + MAX_TOKENS + 1),
            key=lambda token: (quality(token), token),
        )
        yield first, cut
        # Step back for the overlap, again to the best place to start;
        # if several are equally good, the one that repeats the most.
        first = max(
            range(cut - MAX_OVERLAP, cut - MIN_OVERLAP + 1),
            key=lambda token: (quality(token), -token),
        )
    if total > first:
        yield first, total
