"""Explain a function, class or method of an uploaded Python file.

Its place, signature and the code it uses are facts, read by Python's parser.
The explanation is written by the language model. Our own code works out the
line numbers, by finding the lines that the model quotes.
"""

from collections.abc import Sequence
from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.code_intelligence.outline import CodeSymbol, NotPythonError, PythonFile
from app.ingestion.extractors import ExtractionError
from app.ingestion.extractors.text_extractor import extract_text_file
from app.ingestion.tokenizer import find_tokens
from app.llm import generator
from app.llm.generator import GeneratedExplanation, GeneratedStep, LanguageModelError
from app.llm.prompts import EXPLAIN_INSTRUCTIONS, build_explain_prompt
from app.models import Document, DocumentVersion
from app.services import file_storage

# The model reads about 70 tokens per second on a laptop.
MAX_CODE_TOKENS = 2500
MAX_USED_TOKENS = 1200
MAX_USED_PARTS = 6
# A quote like "x" is found everywhere.
MIN_QUOTE_LENGTH = 6


class UnreadableCodeError(Exception):
    """The message is safe to show to users."""


class SymbolNotFoundError(Exception):
    pass


@dataclass(frozen=True)
class CodePart:
    file_name: str
    name: str
    start_line: int
    end_line: int
    text: str


@dataclass(frozen=True)
class Step:
    explanation: str
    start_line: int | None  # None: the quoted line is not in the code
    end_line: int | None


@dataclass(frozen=True)
class Explanation:
    symbol: CodeSymbol
    code: CodePart
    is_complete: bool  # False: too long, so the model did not read the end
    used: Sequence[CodePart]  # what the model read besides the code itself
    summary: str
    steps: Sequence[Step]
    result: str


def list_symbols(db: Session, document: Document) -> list[CodeSymbol]:
    return _read_python(db, document).symbols


def explain(db: Session, document: Document, name: str) -> Explanation:
    """Callers must check first that the user owns the document."""
    file = _read_python(db, document)
    symbols = file.find(name)
    if not symbols:
        raise SymbolNotFoundError
    # A property and its setter have one name. Explain them together, with
    # what is between them.
    first, last = symbols[0], symbols[-1]
    text = file.lines(first.start_line, last.end_line)
    code = CodePart(document.file_name, name, first.start_line, last.end_line, text)
    used = _find_used(db, document, file, symbols)

    shown = _cut(text, MAX_CODE_TOKENS)
    is_complete = shown == text
    prompt = build_explain_prompt(
        CodePart(code.file_name, name, code.start_line, code.end_line, shown),
        is_complete,
        used,
    )
    db.close()  # the model is slow: do not hold a connection while waiting
    generated = generator.generate(EXPLAIN_INSTRUCTIONS, prompt, GeneratedExplanation)
    if not generated.summary.strip():
        raise LanguageModelError("The AI model gave no usable answer. Try again")
    return Explanation(
        first,
        code,
        is_complete,
        used,
        generated.summary.strip(),
        _locate_steps(generated.steps, shown, code.start_line),
        generated.result.strip(),
    )


def _read_python(db: Session, document: Document) -> PythonFile:
    if document.file_type != "py":
        raise UnreadableCodeError("Only Python files can be explained")
    path = db.scalar(
        select(DocumentVersion.storage_path)
        .where(DocumentVersion.document_id == document.id)
        .order_by(DocumentVersion.version_number.desc())
        .limit(1)
    )
    try:
        [section] = extract_text_file(file_storage.read_file(path))
        return PythonFile(section.text)
    except OSError as error:
        raise UnreadableCodeError(
            "The stored file is missing. Upload it again"
        ) from error
    except (ExtractionError, NotPythonError) as error:
        raise UnreadableCodeError("This file is not valid Python") from error


def _find_used(
    db: Session, document: Document, file: PythonFile, symbols: Sequence[CodeSymbol]
) -> list[CodePart]:
    """The uploaded code that these definitions use, as far as the names tell."""
    references = dict.fromkeys(
        reference for symbol in symbols for reference in file.references(symbol)
    )
    others = db.scalars(
        select(Document)
        .where(
            Document.workspace_id == document.workspace_id,
            Document.file_type == "py",
            Document.id != document.id,
        )
        .order_by(Document.file_name)
    ).all()
    files: dict[str, tuple[str, PythonFile | None]] = {}
    parts: list[CodePart] = []
    tokens = 0
    for reference in references:
        if reference.module is None:
            file_name, source = document.file_name, file
        else:
            if reference.module not in files:
                files[reference.module] = _open_module(
                    db, document, others, reference.module
                )
            file_name, source = files[reference.module]
        for symbol in source.find(reference.name) if source else []:
            text = source.code_of(symbol)
            size = _count_tokens(text)
            if tokens + size > MAX_USED_TOKENS:
                continue  # perhaps a shorter one still fits
            tokens += size
            parts.append(
                CodePart(
                    file_name, symbol.name, symbol.start_line, symbol.end_line, text
                )
            )
            if len(parts) == MAX_USED_PARTS:
                return parts
    return parts


def _open_module(
    db: Session, importer: Document, documents: Sequence[Document], module: str
) -> tuple[str, PythonFile | None]:
    """The uploaded file of an import. None if it is not in the workspace."""
    path = f"/{module}.py"
    # The upload may have more folders than the import, or fewer.
    matching = [
        document
        for document in documents
        if f"/{document.file_name}".endswith(path)
        or path.endswith(f"/{document.file_name}")
    ]
    if len(matching) > 1:  # for example "from .models import User"
        folder = importer.file_name.rpartition("/")[0]
        matching = [d for d in matching if d.file_name == f"{folder}{path}".lstrip("/")]
    if len(matching) != 1:
        return module, None  # not uploaded, or not clear which file it is
    try:
        return matching[0].file_name, _read_python(db, matching[0])
    except UnreadableCodeError:
        return module, None


def _locate_steps(
    steps: Sequence[GeneratedStep], text: str, first_line: int
) -> list[Step]:
    """Find the quoted lines.

    Spaces and line breaks are ignored, because the model often writes a call
    that spans several lines in one line. Every other character must be equal.
    """
    # Where each visible character is in the text.
    places = [index for index, letter in enumerate(text) if not letter.isspace()]
    visible = "".join(text[index] for index in places)
    located = []
    position = 0
    for step in steps:
        if not step.explanation.strip():
            continue
        quote = "".join(step.quote.split())
        found = -1
        if len(quote) >= MIN_QUOTE_LENGTH:
            # The same line can occur twice. The steps follow the code, so look
            # after the previous step first.
            found = visible.find(quote, position)
            if found == -1:
                found = visible.find(quote)
        start = end = None
        if found != -1:
            position = found + len(quote)
            start = first_line + text.count("\n", 0, places[found])
            end = first_line + text.count("\n", 0, places[position - 1])
        located.append(Step(step.explanation.strip(), start, end))
    return located


def _cut(text: str, max_tokens: int) -> str:
    """Only whole lines."""
    starts, _ = find_tokens(text)
    if len(starts) <= max_tokens:
        return text
    return text[: starts[max_tokens]].rpartition("\n")[0]


def _count_tokens(text: str) -> int:
    return len(find_tokens(text)[0])
