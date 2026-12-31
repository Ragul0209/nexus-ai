"""The benchmark: questions, and the text that proves each answer.

Chunk IDs change with every upload and every change of the chunker, so the file
stores texts instead. A chunk is correct if it contains one of them.
"""

import subprocess
from collections.abc import Iterator
from enum import StrEnum
from pathlib import Path, PurePosixPath
from typing import Self

from pydantic import BaseModel, Field, model_validator

from app.core.config import BACKEND_DIR

PROJECT_DIR = BACKEND_DIR.parent
BENCHMARK_FILE = PROJECT_DIR / "evaluation" / "benchmark.json"
FILE_TYPES = {".md", ".py"}


class QuestionKind(StrEnum):
    CONCEPTUAL = "conceptual"
    KEYWORD = "keyword"
    API = "api"
    CODE = "code"
    NO_ANSWER = "no_answer"  # the files do not say it; refusing is correct


class Evidence(BaseModel):
    file: str
    text: str = Field(min_length=1)

    def is_in(self, file_name: str, content: str) -> bool:
        # Line breaks and indentation do not matter.
        return file_name == self.file and _one_line(self.text) in _one_line(content)


class Question(BaseModel):
    id: int
    kind: QuestionKind
    question: str = Field(min_length=1)
    expected_answer: str
    key_facts: list[str]  # words that a correct answer should contain
    evidence: list[Evidence]

    @model_validator(mode="after")
    def check_evidence(self) -> Self:
        if bool(self.evidence) == (self.kind == QuestionKind.NO_ANSWER):
            raise ValueError("Exactly the no_answer questions have no evidence")
        return self


class Benchmark(BaseModel):
    commit: str = Field(pattern="^[0-9a-f]{40}$")
    files: list[str]  # files and folders of the project to search in
    questions: list[Question]

    @model_validator(mode="after")
    def check_ids(self) -> Self:
        if len({question.id for question in self.questions}) != len(self.questions):
            raise ValueError("Two questions have the same id")
        return self


def load_benchmark(path: Path = BENCHMARK_FILE) -> Benchmark:
    return Benchmark.model_validate_json(path.read_bytes())


def read_files(benchmark: Benchmark) -> Iterator[tuple[str, bytes]]:
    """The files as they were in that commit, so newer code changes nothing."""
    listing = _git(
        "ls-tree", "-r", "-z", "--name-only", benchmark.commit, "--", *benchmark.files
    )
    for path in listing.decode().split("\0"):
        if PurePosixPath(path).suffix in FILE_TYPES:
            data = _git("show", f"{benchmark.commit}:{path}")
            yield path.removeprefix("backend/"), data


def _git(*arguments: str) -> bytes:
    return subprocess.run(
        ["git", *arguments], cwd=PROJECT_DIR, capture_output=True, check=True
    ).stdout


def _one_line(text: str) -> str:
    return " ".join(text.split())
