import uuid

import pytest

from app.models import Chunk
from app.retrieval import reranker, vector_store
from app.retrieval.results import RetrievedChunk
from tests.test_documents import upload, workspace_id  # noqa: F401  (fixture)
from tests.test_search import ask, contents, index  # noqa: F401  (fixture)


def candidate(text):
    chunk = Chunk(id=uuid.uuid4(), content=text)
    return RetrievedChunk(chunk, "a.txt", score=0.03, dense_rank=7)


@pytest.fixture
def rerank(monkeypatch):
    """Rerank the given texts, using the given scores instead of the model."""

    def run(scores_by_text, limit=5):
        asked = []

        def fake_hybrid(db, workspace_id, question, limit):
            asked.append(limit)
            return [candidate(text) for text in scores_by_text]

        monkeypatch.setattr(reranker, "search_hybrid", fake_hybrid)
        monkeypatch.setattr(
            reranker, "score_texts", lambda _, texts: [scores_by_text[t] for t in texts]
        )
        results = reranker.search_reranked(None, uuid.uuid4(), "question", limit)
        assert asked == [reranker.CANDIDATES]
        return results

    return run


def test_new_order_and_positions(rerank):
    results = rerank({"first": -5.0, "second": 2.0, "third": -1.0})
    assert [(r.chunk.content, r.score, r.hybrid_rank) for r in results] == [
        ("second", 2.0, 2), ("third", -1.0, 3), ("first", -5.0, 1),
    ]
    assert results[0].dense_rank == 7  # the earlier details are kept


def test_limit_applies_after_reranking(rerank):
    results = rerank({"a": 1.0, "b": 2.0, "c": 3.0}, limit=1)
    assert [r.chunk.content for r in results] == ["c"]


def test_equal_scores_keep_the_hybrid_order(rerank):
    assert [r.chunk.content for r in rerank({"a": 1.0, "b": 1.0})] == ["a", "b"]


def test_nothing_found_needs_no_model(monkeypatch):
    def broken():
        raise AssertionError("the model must not be loaded")

    monkeypatch.setattr(reranker, "_load_model", broken)
    assert reranker.score_texts("question", []) == []


def test_real_model_prefers_the_text_that_answers():
    texts = [
        "Passwords are mentioned in many documents about security.",
        "We hash passwords with Argon2 before saving them.",
        "Bananas contain potassium.",
    ]
    related, answer, unrelated = reranker.score_texts(
        "Which algorithm hashes the passwords?", texts
    )
    assert answer > related > unrelated


@pytest.mark.usefixtures("qdrant")
class TestEndpoint:
    def test_real_search(self, api, alice, workspace_id, index):
        upload(api, alice, workspace_id, "a.md", b"Bananas contain potassium.")
        upload(api, alice, workspace_id, "b.md", b"We hash passwords with Argon2.")
        index()
        response = ask(
            api, alice, workspace_id, "How are passwords hashed?", method="reranked"
        )
        best, other = response.json()["results"]
        assert best["file_name"] == "b.md"
        assert best["score"] > other["score"]
        assert {best["hybrid_rank"], other["hybrid_rank"]} == {1, 2}

    def test_only_your_own_workspace_is_searched(
        self, api, alice, bob, workspace_id, index
    ):
        upload(api, alice, workspace_id, data=b"secret alice")
        bobs = api.post("/api/v1/workspaces", json={"name": "Bob"}, headers=bob)
        bobs = bobs.json()["id"]
        upload(api, bob, bobs, data=b"secret bob")
        index()

        def find(user, workspace):
            return ask(api, user, workspace, "secret", method="reranked")

        assert contents(find(alice, workspace_id)) == ["secret alice"]
        assert contents(find(bob, bobs)) == ["secret bob"]
        assert find(bob, workspace_id).status_code == 404

    def test_qdrant_not_running(self, api, alice, workspace_id, monkeypatch):
        def broken(*args):
            raise vector_store.VectorStoreError

        monkeypatch.setattr(vector_store, "search_vectors", broken)
        response = ask(api, alice, workspace_id, method="reranked")
        assert response.status_code == 503
