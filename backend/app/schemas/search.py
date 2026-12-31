import uuid
from enum import StrEnum
from typing import Annotated, Self

from pydantic import BaseModel, Field, StringConstraints

from app.retrieval.results import RetrievedChunk

Question = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=1000)
]


class SearchMethod(StrEnum):
    DENSE = "dense"  # by meaning
    KEYWORD = "keyword"  # by words (BM25)
    HYBRID = "hybrid"  # both, merged with RRF
    RERANKED = "reranked"  # hybrid, then reordered by a slower second model


class SearchRequest(BaseModel):
    workspace_id: uuid.UUID
    question: Question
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
    symbol: str | None  # function, class or method; Python only
    content: str
    chunk_id: uuid.UUID
    document_id: uuid.UUID

    @classmethod
    def from_retrieved(cls, item: RetrievedChunk) -> Self:
        return cls(
            score=item.score,
            dense_rank=item.dense_rank,
            keyword_rank=item.keyword_rank,
            hybrid_rank=item.hybrid_rank,
            file_name=item.file_name,
            page_number=item.chunk.page_number,
            start_line=item.chunk.start_line,
            end_line=item.chunk.end_line,
            symbol=item.chunk.symbol,
            content=item.chunk.content,
            chunk_id=item.chunk.id,
            document_id=item.chunk.document_id,
        )


class SearchResponse(BaseModel):
    results: list[SearchResult]  # best first
