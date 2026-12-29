import uuid

import pytest

from app.models import Chunk
from app.retrieval import hybrid, vector_store
from app.retrieval.fusion import fuse_rankings
from app.retrieval.results import RetrievedChunk
from tests.test_documents import upload, workspace_id  # noqa: F401  (fixture)
from tests.test_search import URL, ask, contents, index  # noqa: F401  (fixture)


def test_points_match_the_formula():
    fused = dict(fuse_rankings([["a", "b"], ["b", "c"]]))
    assert fused == pytest.approx({"a": 1 / 61, "b": 1 / 62 + 1 / 61, "c": 1 / 62})


def test_being_in_both_lists_beats_winning_one():
    fused = fuse_rankings([["a", "x", "both"], ["b", "y", "both"]])
    assert fused[0][0] == "both"


def test_equal_points_keep_the_first_list_first():
    assert [i for i, _ in fuse_rankings([["a", "b"], ["c", "d"]])] == list("acbd")


def test_one_or_no_ranking():
    assert [i for i, _ in fuse_rankings([["a", "b"], []])] == ["a", "b"]
    assert fuse_rankings([[], []]) == fuse_rankings([]) == []


def test_k_controls_how_much_first_place_matters():
    rankings = [["winner", "x", "both"], ["y", "z", "both"]]
    assert fuse_rankings(rankings, k=0)[0][0] == "winner"
    assert fuse_rankings(rankings, k=60)[0][0] == "both"


def test_merging_removes_duplicates_and_reports_positions(monkeypatch):
    a, b, c = (
        RetrievedChunk(Chunk(id=uuid.uuid4()), name, score=9) for name in "abc"
    )
    asked = []

    def fake(results):
        def search(db, workspace_id, question, limit):
            asked.append(limit)
            return results

        return search

    monkeypatch.setattr(hybrid, "search_dense", fake([a, b]))
    monkeypatch.setattr(hybrid, "search_keyword", fake([c, b]))

    results = hybrid.search_hybrid(None, uuid.uuid4(), "question", 5)

    assert [(r.file_name, r.dense_rank, r.keyword_rank) for r in results] == [
        ("b", 2, 2), ("a", 1, None), ("c", None, 1),
    ]
    assert results[0].score == pytest.approx(2 / 62)
    assert len(hybrid.search_hybrid(None, uuid.uuid4(), "question", 1)) == 1
    assert asked == [hybrid.CANDIDATES] * 4  # not only as many as requested


@pytest.mark.usefixtures("qdrant")
class TestEndpoint:
    def test_default_method_uses_both_searches(self, api, alice, workspace_id, index):
        upload(api, alice, workspace_id, "login.md", b"Users log in with an email.")
        upload(api, alice, workspace_id, "code.md", b"See the setting QX_LIMIT_77.")
        upload(api, alice, workspace_id, "fruit.md", b"Bananas contain potassium.")
        index()

        body = {
            "workspace_id": workspace_id,
            "question": "How do I authenticate? QX_LIMIT_77",
        }
        response = api.post(URL, json=body, headers=alice)
        results = {r["file_name"]: r for r in response.json()["results"]}

        assert len(results) == 3  # every chunk only once
        assert results["code.md"]["keyword_rank"] == 1
        assert results["login.md"]["keyword_rank"] is None
        ranks = {r["dense_rank"] for r in results.values()}
        assert ranks == {1, 2, 3}

    def test_new_document_is_found_before_it_is_indexed(
        self, api, alice, workspace_id
    ):
        upload(api, alice, workspace_id, data=b"cat")
        assert contents(ask(api, alice, workspace_id, "cat", method="hybrid")) == [
            "cat"
        ]

    def test_only_your_own_workspace_is_searched(
        self, api, alice, bob, workspace_id, index
    ):
        bobs = api.post("/api/v1/workspaces", json={"name": "Bob"}, headers=bob)
        bobs = bobs.json()["id"]
        upload(api, alice, workspace_id, data=b"secret alice")
        upload(api, bob, bobs, data=b"secret bob")
        index()

        def find(user, workspace):
            return ask(api, user, workspace, "secret", method="hybrid")

        assert contents(find(alice, workspace_id)) == ["secret alice"]
        assert contents(find(bob, bobs)) == ["secret bob"]
        assert find(bob, workspace_id).status_code == 404

    def test_qdrant_not_running(self, api, alice, workspace_id, monkeypatch):
        def broken(*args):
            raise vector_store.VectorStoreError

        monkeypatch.setattr(vector_store, "search_vectors", broken)
        upload(api, alice, workspace_id, data=b"cat")
        response = ask(api, alice, workspace_id, "cat", method="hybrid")
        assert response.status_code == 503
        assert "keyword" in response.json()["detail"]
        keyword = ask(api, alice, workspace_id, "cat", method="keyword")
        assert contents(keyword) == ["cat"]
