"""Split Python code by its structure: one piece per function, class or method.

Python's own parser (ast) reads the code. It never runs it.
"""

import ast
from collections.abc import Iterator, Sequence
from dataclasses import dataclass, replace

from app.ingestion.chunker import MAX_TOKENS, TextChunk, chunk_sections
from app.ingestion.extractors.base import Section
from app.ingestion.tokenizer import find_tokens

# The parser needs far more memory than the file itself. Hand-written code is
# never this long, so larger files are split like ordinary text.
MAX_CHARACTERS = 1_000_000

Definition = ast.FunctionDef | ast.AsyncFunctionDef | ast.ClassDef


@dataclass(frozen=True)
class _Block:
    first_line: int
    last_line: int
    symbol: str | None  # "function", "Class" or "Class.method"; None: other code


def chunk_python(text: str) -> list[TextChunk] | None:
    """None if this is not valid Python; then split it like ordinary text."""
    if len(text) > MAX_CHARACTERS:
        return None
    try:
        module = ast.parse(text)
    except (SyntaxError, ValueError, RecursionError, MemoryError):
        return None  # a mistake in the code, or nested much too deeply

    lines = text.split("\n")
    chunks = []
    for block in _split_body(module.body, lines, 1, len(lines), None):
        # A block that is too long, such as a huge function, becomes several
        # chunks. All of them keep its name.
        section = Section(_text_of(lines, block))
        for chunk in chunk_sections([section], keep_lines=True):
            chunks.append(
                replace(
                    chunk,
                    start_line=chunk.start_line + block.first_line - 1,
                    end_line=chunk.end_line + block.first_line - 1,
                    symbol=block.symbol,
                )
            )
    return chunks


def _split_body(
    body: Sequence[ast.stmt],
    lines: list[str],
    first_line: int,
    last_line: int,
    owner: str | None,
) -> Iterator[_Block]:
    """Cover every line once: the definitions, and the code between them.

    owner: the class whose body this is; None for the file itself.
    """
    next_line = first_line
    previous_end = first_line - 1
    for node in body:
        if isinstance(node, Definition):
            start = _first_line_of(node, lines, max(previous_end, next_line - 1))
            if next_line < start:
                yield _Block(next_line, start - 1, owner)
            if start <= node.end_lineno:
                yield from _split_definition(node, lines, start, owner)
                next_line = node.end_lineno + 1
        previous_end = node.end_lineno
    if next_line <= last_line:
        yield _Block(next_line, last_line, owner)


def _split_definition(
    node: Definition, lines: list[str], start: int, owner: str | None
) -> Iterator[_Block]:
    symbol = f"{owner}.{node.name}" if owner else node.name
    whole = _Block(start, node.end_lineno, symbol)
    # A small class is easier to understand in one piece.
    if isinstance(node, ast.ClassDef) and _is_too_long(_text_of(lines, whole)):
        yield from _split_body(node.body, lines, start, node.end_lineno, symbol)
    else:
        yield whole


def _first_line_of(node: Definition, lines: list[str], previous_end: int) -> int:
    """Include decorators, and comments directly above the definition."""
    start = min([node.lineno, *(item.lineno for item in node.decorator_list)])
    while start - 1 > previous_end and lines[start - 2].lstrip().startswith("#"):
        start -= 1
    return max(start, previous_end + 1)


def _text_of(lines: list[str], block: _Block) -> str:
    return "\n".join(lines[block.first_line - 1 : block.last_line])


def _is_too_long(text: str) -> bool:
    starts, _ = find_tokens(text)
    return len(starts) > MAX_TOKENS
