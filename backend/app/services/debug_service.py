"""Help to investigate an error, using the files of a workspace.

Facts and guesses are kept apart. The place of an error is read from the
traceback and checked against the uploaded files. Causes are ideas of the
language model, and each says whether a quote from the files supports it.
"""

import uuid
from collections.abc import Sequence
from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.code_intelligence.traceback_parser import Frame, ParsedError, parse_error
from app.llm import generator
from app.llm.citations import Citation, find_citations
from app.llm.generator import GeneratedDiagnosis
from app.llm.prompts import DEBUG_INSTRUCTIONS, build_debug_prompt
from app.models import Chunk, Document
from app.retrieval.context import assemble_passages
from app.retrieval.reranker import search_reranked
from app.retrieval.results import RetrievedChunk
from app.services.chat_service import MAX_PASSAGE_TOKENS, MAX_PASSAGES

# The last steps of a traceback are the closest to the problem.
MAX_LOCATIONS = 4
MAX_QUERY_CHARACTERS = 1000
MAX_PROBLEM_CHARACTERS = 3000  # what the model reads of a very long error
NOTHING_FOUND = (
    "The files in this workspace do not contain enough information to "
    "investigate this error."
)


@dataclass(frozen=True)
class Location:
    """A step of the traceback, found in an uploaded file."""

    source: RetrievedChunk
    line: int  # in the uploaded file
    code: str
    function: str | None


@dataclass(frozen=True)
class PossibleCause:
    cause: str
    citations: Sequence[Citation]  # empty: only a guess


@dataclass(frozen=True)
class Diagnosis:
    error: ParsedError
    locations: Sequence[Location]
    diagnosed: bool
    explanation: str
    possible_causes: Sequence[PossibleCause]
    steps: Sequence[str]
    missing_information: Sequence[str]


def investigate(db: Session, workspace_id: uuid.UUID, problem: str) -> Diagnosis:
    """Callers must check first that the user owns the workspace."""
    error = parse_error(problem)
    locations = find_locations(db, workspace_id, error.frames)
    related = search_reranked(
        db, workspace_id, make_query(error, problem), MAX_PASSAGES
    )
    # The places from the traceback come first, then what the search found.
    results = {item.chunk.id: item for item in [l.source for l in locations] + related}
    passages = assemble_passages(list(results.values()), MAX_PASSAGE_TOKENS)

    generated = None
    if passages:
        prompt = build_debug_prompt(_shorten(problem), locations, passages)
        db.close()  # as in chat_service: do not hold a connection while waiting
        generated = generator.generate(DEBUG_INSTRUCTIONS, prompt, GeneratedDiagnosis)
    if generated is None or not generated.related:
        return Diagnosis(error, locations, False, NOTHING_FOUND, [], [], [])

    causes = [
        PossibleCause(item.cause.strip(), find_citations(item.quotes, passages))
        for item in generated.possible_causes
        if item.cause.strip()
    ]
    causes.sort(key=lambda cause: not cause.citations)  # supported ones first
    return Diagnosis(
        error,
        locations,
        True,
        generated.explanation.strip(),
        causes,
        [step.strip() for step in generated.steps if step.strip()],
        [item.strip() for item in generated.missing_information if item.strip()],
    )


def make_query(error: ParsedError, problem: str) -> str:
    """Search for the error itself, not for all the lines of a traceback."""
    if not error.frames:
        return problem[:MAX_QUERY_CHARACTERS]
    own = [frame for frame in error.frames if not frame.is_library]
    functions = [frame.function for frame in own if frame.function]
    # The code that failed names the variables that matter.
    code = own[-1].code if own else None
    parts = [
        error.description[:300],
        error.error_type or "",
        (error.message or "")[:300],
        (code or "")[:200],
        *functions[-3:],
    ]
    return " ".join(part for part in parts if part)[:MAX_QUERY_CHARACTERS]


def find_locations(
    db: Session, workspace_id: uuid.UUID, frames: Sequence[Frame]
) -> list[Location]:
    """The steps that are in uploaded files, starting with the one that failed."""
    if not frames:
        return []
    documents = db.execute(
        select(Document.id, Document.file_name).where(
            Document.workspace_id == workspace_id, Document.file_type == "py"
        )
    ).all()
    locations: list[Location] = []
    seen = set()
    for frame in reversed(frames):
        if frame.is_library or (frame.path, frame.line) in seen:
            continue
        seen.add((frame.path, frame.line))
        path = f"/{frame.path}".lower()
        # "C:/project/app/user.py" is the uploaded "app/user.py" or "user.py".
        matching = [d for d in documents if path.endswith(f"/{d.file_name}".lower())]
        if not matching:
            continue
        document = max(matching, key=lambda d: len(d.file_name))
        location = _find_line(db, document.id, document.file_name, frame)
        if location is not None:
            locations.append(location)
            if len(locations) == MAX_LOCATIONS:
                break
    return locations


def _find_line(
    db: Session, document_id: uuid.UUID, file_name: str, frame: Frame
) -> Location | None:
    """None if the uploaded file does not have the code of the traceback."""
    chunks = select(Chunk).where(Chunk.document_id == document_id)
    at_line = db.scalars(
        chunks.where(Chunk.start_line <= frame.line, Chunk.end_line >= frame.line)
        .order_by(Chunk.chunk_index)
        .limit(1)
    ).first()
    if at_line is not None:
        code = at_line.content.split("\n")[frame.line - at_line.start_line].strip()
        if frame.code is None or code == frame.code:
            source = RetrievedChunk(at_line, file_name, score=0)
            return Location(source, frame.line, code, frame.function)
    if frame.code is None:
        return None
    # The file changed after the error, so look for the same code elsewhere.
    candidates = db.scalars(
        chunks.where(Chunk.content.contains(frame.code, autoescape=True))
        .order_by(Chunk.chunk_index)
    )
    for chunk in candidates:
        for number, line in enumerate(chunk.content.split("\n"), chunk.start_line):
            if line.strip() == frame.code:
                source = RetrievedChunk(chunk, file_name, score=0)
                return Location(source, number, frame.code, frame.function)
    return None


def _shorten(problem: str) -> str:
    """Keep the start and the end: Python prints the error itself last."""
    if len(problem) <= MAX_PROBLEM_CHARACTERS:
        return problem
    third = MAX_PROBLEM_CHARACTERS // 3
    return f"{problem[:third]}\n[...]\n{problem[-2 * third:]}"
