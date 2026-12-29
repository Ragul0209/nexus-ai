import uuid
from enum import StrEnum
from typing import Annotated

from pydantic import BaseModel, Field, StringConstraints


class SearchMethod(StrEnum):
    DENSE = "dense"  # by meaning
    KEYWORD = "keyword"  # by words (BM25)
    HYBRID = "hybrid"  # both, merged with RRF
    RERANKED = "reranked"  # hybrid, then reordered by a slower second model


class SearchRequest(BaseModel):
    workspace_id: uuid.UUID
    question: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=1000)
    ]
    method: SearchMethod = SearchMethod.HYBRID
    limit: int = Field(default=5, ge=1, le=20)


class SearchResult(BaseModel):
    score: float  # never compare scores of different methods
    dense_rank: int | None  # position in the search by meaning
    keyword_rank: int | None  # position in the keyword search
    hybrid_rank: int | None  # position before reranking
    file_name: str
    page_number: int | None  # PDF only
    start_line: int | None  # TXT, Markdown and Python only
    end_line: int | None
    content: str
    chunk_id: uuid.UUID
    document_id: uuid.UUID


class SearchResponse(BaseModel):
    results: list[SearchResult]  # best first
