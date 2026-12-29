import uuid
from enum import StrEnum
from typing import Annotated

from pydantic import BaseModel, Field, StringConstraints


class SearchMethod(StrEnum):
    DENSE = "dense"  # by meaning
    KEYWORD = "keyword"  # by words (BM25)


class SearchRequest(BaseModel):
    workspace_id: uuid.UUID
    question: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=1000)
    ]
    method: SearchMethod = SearchMethod.DENSE
    limit: int = Field(default=5, ge=1, le=20)


class SearchResult(BaseModel):
    score: float  # never compare scores of different methods
    file_name: str
    page_number: int | None  # PDF only
    start_line: int | None  # TXT, Markdown and Python only
    end_line: int | None
    content: str
    chunk_id: uuid.UUID
    document_id: uuid.UUID


class SearchResponse(BaseModel):
    results: list[SearchResult]  # best first
