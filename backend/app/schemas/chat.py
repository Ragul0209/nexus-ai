import uuid

from pydantic import BaseModel

from app.schemas.search import Question, SearchResult


class ChatRequest(BaseModel):
    workspace_id: uuid.UUID
    question: Question


class ChatResponse(BaseModel):
    answered: bool  # False: the documents do not contain the answer
    answer: str
    passages: list[SearchResult]  # what the answer is based on
