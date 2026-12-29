"""BM25: score texts by the words they share with a question.

1. Rare words count more than common ones.
2. Each repetition of a word adds less than the one before.
3. Long texts get a small penalty, because they contain more words anyway.
"""

import heapq
import math
import re
from array import array
from collections import Counter, defaultdict

# The usual starting values. The evaluation phase can test others.
K1 = 1.5  # how much repeated words still help
B = 0.75  # how strong the penalty for long texts is

_WORD = re.compile(r"\w+")
# get_user | getUser | HTTPServer: at "_", and before a new capitalised word.
_PART_BORDER = re.compile(r"_+|(?<=[a-z0-9])(?=[A-Z])|(?<=[A-Z])(?=[A-Z][a-z])")


def split_words(text: str) -> list[str]:
    """Lowercase words. A code name gives itself and its parts:
    "getUser" becomes "getuser", "get" and "user"."""
    words = []
    for match in _WORD.findall(text):
        whole = match.lower()
        words.append(whole)
        for part in _PART_BORDER.split(match):
            if part and part.lower() != whole:
                words.append(part.lower())
    return words


class BM25Index:
    """Like the index of a book: each word leads to the texts that contain it."""

    def __init__(self) -> None:
        self._lengths = array("I")  # number of words in each text
        self._total_length = 0
        # word -> [text number, count, text number, count, ...]
        # An array needs far less memory than a list of pairs.
        self._places: defaultdict[str, array] = defaultdict(lambda: array("I"))

    def add(self, text: str) -> None:
        """Texts are numbered 0, 1, 2, ... in the order they are added."""
        number = len(self._lengths)
        words = split_words(text)
        self._lengths.append(len(words))
        self._total_length += len(words)
        for word, count in Counter(words).items():
            self._places[word].extend((number, count))

    def search(self, question: str, limit: int) -> list[tuple[int, float]]:
        """(text number, score), best first. Texts sharing no word are left out."""
        text_count = len(self._lengths)
        scores: defaultdict[int, float] = defaultdict(float)
        # Sorted, so that adding up gives exactly the same score every time.
        for word in sorted(set(split_words(question))):
            places = self._places.get(word)  # [] would add the word to the index
            if places is None:
                continue
            containing = len(places) // 2
            rarity = math.log(
                1 + (text_count - containing + 0.5) / (containing + 0.5)
            )
            average = self._total_length / text_count
            for number, count in zip(places[::2], places[1::2]):
                length_penalty = 1 - B + B * self._lengths[number] / average
                scores[number] += (
                    rarity * count * (K1 + 1) / (count + K1 * length_penalty)
                )
        # With equal scores, the earlier text comes first.
        return heapq.nsmallest(
            limit, scores.items(), key=lambda item: (-item[1], item[0])
        )
