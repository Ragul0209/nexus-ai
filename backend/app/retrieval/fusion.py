"""Reciprocal Rank Fusion (RRF): merge several rankings into one.

Scores of different search methods cannot be added, because each method has its
own scale. Positions can: every ranking gives an item 1 / (K + position) points.
"""

from collections import defaultdict
from collections.abc import Hashable, Iterable, Sequence

# The usual value. A larger K makes the difference between first and tenth place
# smaller, so being in several rankings matters more than winning one of them.
K = 60


def fuse_rankings[T: Hashable](
    rankings: Iterable[Sequence[T]], k: int = K
) -> list[tuple[T, float]]:
    """(item, points), best first. Each ranking lists its best item first.

    With equal points, the item that was seen first stays first.
    """
    points: defaultdict[T, float] = defaultdict(float)
    for ranking in rankings:
        for position, item in enumerate(ranking, start=1):
            points[item] += 1 / (k + position)
    return sorted(points.items(), key=lambda pair: pair[1], reverse=True)
