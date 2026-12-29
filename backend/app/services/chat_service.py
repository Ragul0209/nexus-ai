"""Answer questions from a workspace's documents (RAG)."""

import uuid
from collections.abc import Sequence
from dataclasses import dataclass

from sqlalchemy.orm import Session

from app.llm import gemini
from app.llm.prompts import ANSWER_INSTRUCTIONS, build_prompt
from app.retrieval.hybrid import search_hybrid
from app.retrieval.results import RetrievedChunk

PASSAGE_COUNT = 5
NOT_ENOUGH_INFORMATION = (
    "The documents in this workspace do not contain enough information "
    "to answer this question."
)


@dataclass(frozen=True)
class ChatAnswer:
    answered: bool
    answer: str
    passages: Sequence[RetrievedChunk]  # what Gemini read; empty if not answered


def answer_question(db: Session, workspace_id: uuid.UUID, question: str) -> ChatAnswer:
    """Callers must check first that the user owns the workspace."""
    not_answered = ChatAnswer(False, NOT_ENOUGH_INFORMATION, [])
    passages = search_hybrid(db, workspace_id, question, PASSAGE_COUNT)
    if not passages:
        return not_answered

    prompt = build_prompt(question, passages)
    # Gemini can take many seconds. Give the database connection back first, so
    # that waiting questions do not use up all connections.
    db.close()
    generated = gemini.generate_answer(ANSWER_INSTRUCTIONS, prompt)
    if not generated.answered or not generated.answer.strip():
        return not_answered
    return ChatAnswer(True, generated.answer.strip(), passages)
