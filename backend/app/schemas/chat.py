import uuid
from typing import Self

from pydantic import BaseModel

from app.llm.citations import Citation
from app.schemas.search import Question, SearchResult


class ChatRequest(BaseModel):
    workspace_id: uuid.UUID
    question: Question
    # Empty: start a new conversation.
    conversation_id: uuid.UUID | None = None


class CitationResponse(BaseModel):
    """Text that supports the answer, and where it is in the document."""

    number: int  # 1, 2, 3, ...
    file_name: str
    page_number: int | None  # PDF only
    start_line: int | None  # of the quote; TXT, Markdown and Python only
    end_line: int | None
    symbol: str | None  # function, class or method; Python only
    quote: str
    document_id: uuid.UUID
    chunk_id: uuid.UUID

    @classmethod
    def from_citation(cls, number: int, citation: Citation) -> Self:
        chunk = citation.source.chunk
        return cls(
            number=number,
            file_name=citation.source.file_name,
            page_number=chunk.page_number,
            start_line=citation.start_line,
            end_line=citation.end_line,
            symbol=chunk.symbol,
            quote=citation.quote,
            document_id=chunk.document_id,
            chunk_id=chunk.id,
        )


class ChatResponse(BaseModel):
    answered: bool  # False: the documents do not contain the answer
    answer: str
    citations: list[CitationResponse]  # at least one if answered
    passages: list[SearchResult]  # everything the model read
    conversation_id: uuid.UUID  # send it with the next question
    # How a follow-up question was understood; None if it was not changed.
    standalone_question: str | None
