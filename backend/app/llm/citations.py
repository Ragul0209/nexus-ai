"""Turn the model's quotes into citations that really exist.

The model only copies text. Where that text comes from is found by our own
code, so the model cannot invent a file, a page or a line number.
"""

import re
from collections.abc import Sequence
from dataclasses import dataclass

from app.retrieval.context import Passage
from app.retrieval.results import RetrievedChunk

# A quote like "the" is found everywhere and proves nothing.
MIN_QUOTE_LENGTH = 8

# Some models put several quotes into one text: first one", "second one
_BETWEEN_QUOTES = re.compile(r'"\s*,\s*"')


@dataclass(frozen=True)
class Citation:
    source: RetrievedChunk
    quote: str  # exactly as it is in the document
    start_line: int | None  # of the quote itself, not of the whole chunk
    end_line: int | None


def find_citations(
    quotes: Sequence[str], passages: Sequence[Passage]
) -> list[Citation]:
    """Citations for the quotes that really are in a passage; the rest is dropped."""
    citations: list[Citation] = []
    for quote in quotes:
        found = [_find(quote, passages)]
        if found == [None]:
            # Perhaps the model added quotation marks around the text. Without
            # them, every word must still be in the passage.
            parts = _BETWEEN_QUOTES.split(quote.strip(' \n",'))
            found = [_find(part, passages) for part in parts]
        for citation in found:
            if citation is not None and citation not in citations:
                citations.append(citation)
    return citations


def _find(quote: str, passages: Sequence[Passage]) -> Citation | None:
    words = quote.split()
    if len(" ".join(words)) < MIN_QUOTE_LENGTH:
        return None
    # Line breaks and capitals may differ, but every word must be the same.
    pattern = re.compile(r"\s+".join(map(re.escape, words)), re.IGNORECASE)
    for passage in passages:
        chunk = passage.source.chunk
        match = pattern.search(chunk.content)
        if match is None:
            continue
        start_line = end_line = None
        if chunk.start_line is not None:
            start_line = chunk.start_line + chunk.content.count("\n", 0, match.start())
            end_line = start_line + match.group().count("\n")
        return Citation(passage.source, match.group(), start_line, end_line)
    return None
