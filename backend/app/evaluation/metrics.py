"""How good is one ranking? Each function gets the positions, best first:
True where the result holds the answer. "total" is how many such results exist.
"""

import math
from collections.abc import Sequence


def recall_at_k(correct: Sequence[bool], total: int, k: int) -> float:
    """Which share of everything useful is in the first k results?"""
    return sum(correct[:k]) / total


def precision_at_k(correct: Sequence[bool], k: int) -> float:
    """Which share of the first k results is useful?"""
    return sum(correct[:k]) / k


def reciprocal_rank(correct: Sequence[bool]) -> float:
    """1 if the first result is useful, 1/2 if only the second is, and so on.

    The average over all questions is called MRR (mean reciprocal rank).
    """
    for rank, is_correct in enumerate(correct, start=1):
        if is_correct:
            return 1 / rank
    return 0.0


def ndcg_at_k(correct: Sequence[bool], total: int, k: int) -> float:
    """1 if all useful results come first; less, the further down they are."""
    gained = _discounted(correct[:k])
    best_possible = _discounted([True] * min(total, k))
    return gained / best_possible


def _discounted(correct: Sequence[bool]) -> float:
    return sum(
        1 / math.log2(rank + 1)
        for rank, is_correct in enumerate(correct, start=1)
        if is_correct
    )
