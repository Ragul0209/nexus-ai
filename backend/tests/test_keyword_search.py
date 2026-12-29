import math

import pytest

from app.retrieval import embeddings, keyword, vector_store
from app.retrieval.bm25 import BM25Index, split_words
from tests.test_documents import (  # noqa: F401  (workspace_id is a fixture)
    URL as DOCUMENTS_URL,
    make_text,
    upload,
    workspace_id,
)
from tests.test_search import ask, contents


def rank(question, *texts, limit=10):
    index = BM25Index()
    for text in texts:
        index.add(text)
    return index.search(question, limit)


def order(question, *texts):
    return [number for number, _ in rank(question, *texts)]


@pytest.mark.parametrize(
    ("text", "words"),
    [
        ("Log in, please!", ["log", "in", "please"]),
        ("getUserName", ["getusername", "get", "user", "name"]),
        ("get_user", ["get_user", "get", "user"]),
        ("HTTPServer", ["httpserver", "http", "server"]),
        ("__init__", ["__init__", "init"]),
        ("/api/v1/me", ["api", "v1", "me"]),
        ("MAX_SIZE", ["max_size", "max", "size"]),
        ("Café naïve", ["café", "naïve"]),
        ("...", []),
    ],
)
def test_split_words(text, words):
    assert split_words(text) == words


def test_score_matches_the_formula_worked_out_by_hand():
    # "cat" is in 1 of 2 texts, once. Lengths are 2 and 4, so the average is 3.
    [(number, score)] = rank("cat", "cat sat", "a dog ran off")
    rarity = math.log(1 + 1.5 / 1.5)
    assert number == 0
    assert score == pytest.approx(rarity * 2.5 / (1 + 1.5 * (0.25 + 0.75 * 2 / 3)))


def test_rare_words_count_more():
    assert order("the argon2", "the the the", "argon2 is good", "the end")[0] == 1


def test_repeating_a_word_helps_less_each_time():
    one, two, three = (
        dict(rank("cat", "cat " * n + "x " * (9 - n), "dog " * 9))[0]
        for n in (1, 2, 3)
    )
    assert two - one > three - two > 0


def test_shorter_text_wins_when_the_rest_is_equal():
    assert order("cat", "cat " + "word " * 50, "cat here") == [1, 0]


def test_equal_scores_keep_their_order_and_limit_works():
    assert [n for n, _ in rank("cat", "cat a", "cat b", "cat c", limit=2)] == [0, 1]


def test_no_shared_word_means_no_result():
    assert rank("pizza", "cat", "dog") == rank("cat") == rank("?!", "cat") == []


@pytest.fixture(autouse=True)
def empty_memory():
    keyword._indexes.clear()
    yield
    keyword._indexes.clear()


def find(api, user, workspace_id, question, **extra):
    return ask(api, user, workspace_id, question, method="keyword", **extra)


@pytest.fixture
def builds(monkeypatch):
    """Counts how often a word index is built."""
    built = []
    build = keyword._build_index

    def counted(db, workspace_id):
        built.append(workspace_id)
        return build(db, workspace_id)

    monkeypatch.setattr(keyword, "_build_index", counted)
    return built


def test_exact_names_are_found_without_qdrant_or_the_model(
    api, alice, workspace_id, monkeypatch
):
    def broken(*args):
        raise AssertionError("keyword search must not need this")

    monkeypatch.setattr(vector_store, "search_vectors", broken)
    monkeypatch.setattr(embeddings, "embed_documents", broken)
    code = b"import os\n\ndef get_current_user(token):\n    return token\n"
    document = upload(api, alice, workspace_id, "auth.py", code).json()
    upload(api, alice, workspace_id, "notes.txt", b"nothing useful in this one")

    for question in ("where is get_current_user?", "current user"):
        [result] = find(api, alice, workspace_id, question).json()["results"]
        assert result["file_name"] == "auth.py"
        assert result["document_id"] == document["id"]
        assert (result["start_line"], result["score"] > 0) == (1, True)


def test_only_your_own_workspace_is_searched(api, alice, bob, workspace_id):
    bobs = api.post("/api/v1/workspaces", json={"name": "Bob"}, headers=bob)
    bobs = bobs.json()["id"]
    upload(api, alice, workspace_id, data=b"secret alice")
    upload(api, bob, bobs, data=b"secret bob")

    assert contents(find(api, alice, workspace_id, "secret")) == ["secret alice"]
    assert contents(find(api, bob, bobs, "secret")) == ["secret bob"]
    assert find(api, bob, workspace_id, "secret").status_code == 404


def test_index_is_remembered_until_the_documents_change(
    api, alice, workspace_id, builds
):
    def search():
        return set(contents(find(api, alice, workspace_id, "cat")))

    a = upload(api, alice, workspace_id, "a.txt", b"cat one").json()
    assert search() == search() == {"cat one"}
    assert len(builds) == 1

    upload(api, alice, workspace_id, "b.txt", b"cat two")
    assert search() == {"cat one", "cat two"}
    upload(api, alice, workspace_id, "b.txt", b"cat three")
    assert search() == {"cat one", "cat three"}
    api.delete(f"{DOCUMENTS_URL}/{a['id']}", headers=alice)
    assert search() == {"cat three"}
    assert len(builds) == 4


def test_only_recent_indexes_are_kept(api, alice, workspace_id, builds, monkeypatch):
    monkeypatch.setattr(keyword, "MAX_INDEXES", 1)
    other = api.post("/api/v1/workspaces", json={"name": "Other"}, headers=alice)
    for one in (workspace_id, other.json()["id"], workspace_id):
        assert contents(find(api, alice, one, "cat")) == []
        assert len(keyword._indexes) == 1
    assert len(builds) == 3


def test_limit_and_long_documents(api, alice, workspace_id):
    upload(api, alice, workspace_id, data=make_text("some", 1000))
    assert len(contents(find(api, alice, workspace_id, "line"))) == 5
    assert len(contents(find(api, alice, workspace_id, "line", limit=2))) == 2
    [best, *_] = contents(find(api, alice, workspace_id, "line 777"))
    assert "some line 777 is here." in best


def test_unknown_method_is_rejected(api, alice, workspace_id):
    assert ask(api, alice, workspace_id, method="magic").status_code == 422
