"""Reranking: read the question together with each candidate, then reorder them.

The embedding model turns question and chunk into vectors separately, so chunks
can be prepared in advance. A cross-encoder reads both together. That lets it
compare them word by word, but it must do so for every pair, at question time.
So it only looks at the few candidates that hybrid search found.
"""

from __future__ import annotations

import uuid
from collections.abc import Sequence
from dataclasses import replace
from functools import lru_cache
from threading import Lock
from typing import TYPE_CHECKING

from sqlalchemy.orm import Session

from app.retrieval.hybrid import search_hybrid
from app.retrieval.results import RetrievedChunk

if TYPE_CHECKING:
    from sentence_transformers import CrossEncoder

MODEL_NAME = "cross-encoder/ms-marco-MiniLM-L-6-v2"
# This exact version, so that the scores never change without us noticing.
MODEL_REVISION = "233902d25c440f23af6f7d6e94d2946bac0bee0a"

# 20 full chunks take about 1.4 seconds on a laptop CPU.
CANDIDATES = 20
BATCH_SIZE = 8

# One request at a time, for the same reasons as in embeddings.py.
_model_lock = Lock()


@lru_cache(maxsize=1)
def _load_model() -> CrossEncoder:
    """Downloaded from Hugging Face the first time, then read from disk."""
    from sentence_transformers import CrossEncoder  # slow, so only when needed

    return CrossEncoder(MODEL_NAME, revision=MODEL_REVISION, device="cpu")


def score_texts(question: str, texts: Sequence[str]) -> list[float]:
    """How well each text answers the question. Higher is better.

    The scores have no fixed range and are often negative. The model reads 512
    tokens of question and text together, so a very long question makes it
    ignore the end of a long text.
    """
    if not texts:
        return []
    with _model_lock:
        scores = _load_model().predict(
            [(question, text) for text in texts],
            batch_size=BATCH_SIZE,
            show_progress_bar=False,
        )
    return [float(score) for score in scores]


def search_reranked(
    db: Session, workspace_id: uuid.UUID, question: str, limit: int
) -> list[RetrievedChunk]:
    """Best first. Callers must check first that the user owns the workspace."""
    candidates = search_hybrid(db, workspace_id, question, max(limit, CANDIDATES))
    scores = score_texts(question, [found.chunk.content for found in candidates])
    results = [
        replace(found, score=score, hybrid_rank=rank)
        for rank, (found, score) in enumerate(zip(candidates, scores), start=1)
    ]
    # With equal scores, the order of the hybrid search stays.
    results.sort(key=lambda result: result.score, reverse=True)
    return results[:limit]
