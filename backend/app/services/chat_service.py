"""Answer questions from a workspace's documents (RAG)."""

import uuid
from collections.abc import Sequence
from dataclasses import dataclass

from sqlalchemy.orm import Session

from app.llm import generator
from app.llm.prompts import ANSWER_INSTRUCTIONS, build_prompt
from app.retrieval.reranker import search_reranked
from app.retrieval.results import RetrievedChunk

# On a laptop the model spends most of its time reading, about 9 seconds per
# passage. Reranking takes under 2 seconds and makes three passages enough.
PASSAGE_COUNT = 3
NOT_ENOUGH_INFORMATION = (
    "The documents in this workspace do not contain enough information "
    "to answer this question."
)


@dataclass(frozen=True)
class ChatAnswer:
    answered: bool
    answer: str
    passages: Sequence[RetrievedChunk]  # what the model read; empty if not answered


def answer_question(db: Session, workspace_id: uuid.UUID, question: str) -> ChatAnswer:
    """Callers must check first that the user owns the workspace."""
    not_answered = ChatAnswer(False, NOT_ENOUGH_INFORMATION, [])
    passages = search_reranked(db, workspace_id, question, PASSAGE_COUNT)
    if not passages:
        return not_answered

    prompt = build_prompt(question, passages)
    # The model can take many seconds. Give the database connection back first, so
    # that waiting questions do not use up all connections.
    db.close()
    generated = generator.generate_answer(ANSWER_INSTRUCTIONS, prompt)
    if not generated.answered or not generated.answer.strip():
        return not_answered
    return ChatAnswer(True, generated.answer.strip(), passages)
