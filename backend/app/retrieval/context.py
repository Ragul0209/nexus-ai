"""Prepare the retrieved chunks for the language model."""

from collections.abc import Sequence
from dataclasses import dataclass

from app.retrieval.results import RetrievedChunk

# Shorter repetitions are probably a coincidence.
MIN_OVERLAP = 40


@dataclass(frozen=True)
class Passage:
    source: RetrievedChunk
    text: str  # the chunk's text without what an earlier passage already says


def assemble_passages(
    results: Sequence[RetrievedChunk], max_tokens: int
) -> list[Passage]:
    """Take the best results until max_tokens is reached, and repeat nothing.

    Neighbouring chunks of a document share some text on purpose. The model
    would only waste time reading it again.
    """
    passages: list[Passage] = []
    tokens = 0
    for result in results:
        tokens += result.chunk.token_count
        if tokens > max_tokens:
            break
        text = result.chunk.content
        for earlier in passages:
            other = earlier.source.chunk
            if other.content == result.chunk.content:
                text = ""  # the same text in another file
            elif other.document_id == result.chunk.document_id:
                text = _without_overlap(text, other.content)
        if text.strip():
            passages.append(Passage(result, text))
    return passages


def _without_overlap(text: str, other: str) -> str:
    for size in range(min(len(text), len(other)), MIN_OVERLAP - 1, -1):
        if other.endswith(text[:size]):  # text comes after the other one
            return text[size:]
        if other.startswith(text[-size:]):  # text comes before it
            return text[:-size]
    return text
