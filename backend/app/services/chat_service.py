"""Answer questions from a workspace's documents (RAG)."""

import logging
import uuid
from collections.abc import Sequence
from dataclasses import dataclass

from sqlalchemy.orm import Session

from app.ingestion.chunker import MAX_TOKENS
from app.llm import generator
from app.llm.citations import Citation, find_citations
from app.llm.generator import GeneratedAnswer
from app.llm.prompts import ANSWER_INSTRUCTIONS, build_prompt
from app.retrieval.context import assemble_passages
from app.retrieval.reranker import search_reranked
from app.retrieval.results import RetrievedChunk

logger = logging.getLogger(__name__)

# On a laptop the model spends most of its time reading. This much text is three
# full chunks, or more of them if they are small, such as short functions.
MAX_PASSAGE_TOKENS = 3 * MAX_TOKENS
MAX_PASSAGES = 10
NOT_ENOUGH_INFORMATION = (
    "The documents in this workspace do not contain enough information "
    "to answer this question."
)


@dataclass(frozen=True)
class ChatAnswer:
    answered: bool
    answer: str
    # Both are empty if not answered.
    citations: Sequence[Citation]
    passages: Sequence[RetrievedChunk]  # what the model read


def answer_question(db: Session, workspace_id: uuid.UUID, question: str) -> ChatAnswer:
    """Callers must check first that the user owns the workspace."""
    not_answered = ChatAnswer(False, NOT_ENOUGH_INFORMATION, [], [])
    passages = assemble_passages(
        search_reranked(db, workspace_id, question, MAX_PASSAGES), MAX_PASSAGE_TOKENS
    )
    if not passages:
        return not_answered

    prompt = build_prompt(question, passages)
    # The model can take many seconds. Give the database connection back first, so
    # that waiting questions do not use up all connections.
    db.close()
    generated = generator.generate(ANSWER_INSTRUCTIONS, prompt, GeneratedAnswer)
    if not generated.answered or not generated.answer.strip():
        return not_answered
    citations = find_citations(generated.quotes, passages)
    if not citations:
        # The model could not prove its answer, so it may be invented.
        logger.warning("Answer rejected: none of its quotes is in the passages")
        return not_answered
    return ChatAnswer(
        True,
        generated.answer.strip(),
        citations,
        [passage.source for passage in passages],
    )
