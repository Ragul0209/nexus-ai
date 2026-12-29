from concurrent.futures import ThreadPoolExecutor

import numpy as np
import pytest

from app.ingestion.chunker import MAX_TOKENS
from app.ingestion.tokenizer import find_tokens
from app.retrieval.embeddings import (
    QUERY_INSTRUCTION,
    VECTOR_SIZE,
    embed_documents,
    embed_query,
)

PASSAGES = {
    "login": "Users log in with their email and password and receive an access token.",
    "database": "The connection pool keeps database connections open for reuse.",
    "upload": "Files larger than 20 MB are rejected when they are uploaded.",
    "pizza": "Bake the pizza for ten minutes until the cheese has melted.",
}


def test_vectors_have_the_right_shape_and_length():
    vectors = embed_documents(list(PASSAGES.values()))

    assert vectors.shape == (len(PASSAGES), VECTOR_SIZE)
    assert np.allclose(np.linalg.norm(vectors, axis=1), 1, atol=1e-5)
    assert embed_query("How do I sign in?").shape == (VECTOR_SIZE,)


@pytest.mark.parametrize(
    ("question", "expected"),
    [
        # None of these shares an important word with its passage.
        ("How do I sign in?", "login"),
        ("Why is my SQL server link being shared?", "database"),
        ("What is the maximum size of a document I can send?", "upload"),
        ("Italian cooking instructions", "pizza"),
    ],
)
def test_question_finds_the_passage_with_the_same_meaning(question, expected):
    scores = embed_documents(list(PASSAGES.values())) @ embed_query(question)
    assert list(PASSAGES)[int(scores.argmax())] == expected


def test_only_questions_get_the_instruction():
    text = "access token"
    assert np.allclose(
        embed_query(text), embed_documents([QUERY_INSTRUCTION + text])[0], atol=1e-5
    )
    assert not np.allclose(embed_query(text), embed_documents([text])[0], atol=1e-2)


def test_grouping_does_not_change_the_result():
    # Different lengths, more than one batch: order and values must hold.
    texts = [f"Item {number}. " + "detail " * (number % 40) for number in range(50)]
    together = embed_documents(texts)
    for index in (0, 31, 32, 49):
        alone = embed_documents([texts[index]])[0]
        assert np.allclose(together[index], alone, atol=1e-4)


def test_the_end_of_the_largest_chunk_is_not_ignored():
    def change_from_last_word(length):
        start = "word " * (length - 1)
        assert len(find_tokens(start + "pizza")[0]) == length
        one, two = embed_documents([start + "pizza", start + "database"])
        return np.abs(one - two).max()

    assert change_from_last_word(MAX_TOKENS) > 1e-3
    # Proof that the limit is real: the model never sees the 600th token.
    assert change_from_last_word(600) < 1e-5


def test_several_threads_can_embed_at_once():
    texts = list(PASSAGES.values()) * 4
    expected = embed_documents(texts)
    with ThreadPoolExecutor(8) as pool:
        results = list(pool.map(lambda text: embed_documents([text])[0], texts))
    assert np.allclose(results, expected, atol=1e-4)


def test_no_texts_give_no_vectors():
    assert len(embed_documents([])) == 0
