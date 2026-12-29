"""Turn text into vectors: lists of 384 numbers that represent its meaning.

Vectors always have length 1, so the dot product of two of them is their
cosine similarity.
"""

from __future__ import annotations

from collections.abc import Sequence
from functools import lru_cache
from threading import Lock
from typing import TYPE_CHECKING

from app.ingestion.tokenizer import MODEL_NAME, MODEL_REVISION

if TYPE_CHECKING:
    import numpy as np
    from sentence_transformers import SentenceTransformer

VECTOR_SIZE = 384
# Texts processed together. Sizes 1 to 32 were equally fast on a laptop CPU;
# a small one needs less memory. A graphics card would need a larger one.
BATCH_SIZE = 8

# From the model's documentation: for questions only, never for documents.
QUERY_INSTRUCTION = "Represent this sentence for searching relevant passages: "

# One text batch at a time: the tokenizer inside the model cannot be shared by
# several threads, and one run already uses all of the processor's cores.
_model_lock = Lock()


@lru_cache(maxsize=1)
def _load_model() -> SentenceTransformer:
    """Downloaded from Hugging Face the first time, then read from disk."""
    # Imported here because it takes seconds, and most of the app (and most
    # of the tests) never needs it.
    from sentence_transformers import SentenceTransformer

    return SentenceTransformer(MODEL_NAME, revision=MODEL_REVISION, device="cpu")


def embed_documents(texts: Sequence[str]) -> np.ndarray:
    """One row of VECTOR_SIZE numbers per text, in the same order.

    The model ignores everything after 512 tokens. The chunker keeps chunks
    below that; other callers must check it themselves.
    """
    with _model_lock:
        return _load_model().encode(
            list(texts),
            batch_size=BATCH_SIZE,
            normalize_embeddings=True,
            show_progress_bar=False,
        )


def embed_query(question: str) -> np.ndarray:
    """The vector of a question, to compare with document vectors."""
    return embed_documents([QUERY_INSTRUCTION + question])[0]
