from datetime import UTC, datetime

import pytest
from sqlalchemy import delete, func, select, update

from app.api.v1 import search
from app.models import RetrievalLog, Workspace
from app.retrieval.vector_store import VectorStoreError
from app.schemas.search import SearchMethod
from tests.test_documents import upload, workspace_id  # noqa: F401  (fixture)
from tests.test_search import ask

URL = "/api/v1/search/history"

pytestmark = pytest.mark.usefixtures("qdrant")


def find(api, user, workspace_id, question):
    response = ask(api, user, workspace_id, question, method="keyword")
    assert response.status_code == 200
    return response.json()["results"]


def history(api, user, workspace_id, **params):
    params["workspace_id"] = workspace_id
    return api.get(URL, params=params, headers=user)


def test_searches_are_saved(api, db, alice, workspace_id):
    upload(api, alice, workspace_id, "pets.md", b"A cat is an animal.")
    [result] = find(api, alice, workspace_id, " cat ")

    [item] = history(api, alice, workspace_id).json()
    assert (item["question"], item["method"]) == ("cat", "keyword")
    assert item["result_count"] == 1
    assert item["latency_ms"] > 0
    [chunk_id] = db.scalar(select(RetrievalLog.retrieved_chunk_ids))
    assert str(chunk_id) == result["chunk_id"]


def test_searches_without_results_are_saved_too(api, alice, workspace_id):
    assert find(api, alice, workspace_id, "nothing") == []
    [item] = history(api, alice, workspace_id).json()
    assert item["result_count"] == 0


def test_newest_first_and_in_parts(api, db, alice, workspace_id):
    # Each test is one transaction, in which now() never moves. So set the times.
    for day, question in enumerate(["old", "middle", "new"], start=1):
        find(api, alice, workspace_id, question)
        db.execute(
            update(RetrievalLog)
            .where(RetrievalLog.query == question)
            .values(created_at=datetime(2026, 1, day, tzinfo=UTC))
        )
    first = history(api, alice, workspace_id, limit=2).json()
    rest = history(api, alice, workspace_id, limit=2, offset=2).json()
    assert [i["question"] for i in first + rest] == ["new", "middle", "old"]
    assert len(first) == 2


def test_failed_searches_are_not_saved(api, alice, workspace_id, monkeypatch):
    def broken(*_):
        raise VectorStoreError

    monkeypatch.setitem(search.SEARCH_METHODS, SearchMethod.DENSE, broken)
    assert ask(api, alice, workspace_id).status_code == 503
    assert history(api, alice, workspace_id).json() == []


def test_results_arrive_even_if_saving_fails(
    api, db, alice, workspace_id, monkeypatch, caplog
):
    def workspace_disappears(*_):
        db.execute(delete(Workspace))
        db.commit()
        return []

    monkeypatch.setitem(
        search.SEARCH_METHODS, SearchMethod.KEYWORD, workspace_disappears
    )
    assert find(api, alice, workspace_id, "my secret question") == []
    assert "Could not save a search" in caplog.text
    assert "secret" not in caplog.text


def test_history_is_private(api, alice, bob, workspace_id):
    find(api, alice, workspace_id, "cat")
    assert history(api, bob, workspace_id).status_code == 404
    assert history(api, None, workspace_id).status_code == 401
    params = {"workspace_id": workspace_id}
    assert api.delete(URL, params=params, headers=bob).status_code == 404
    assert len(history(api, alice, workspace_id).json()) == 1


def test_clearing_affects_one_workspace(api, db, alice, workspace_id):
    other = api.post("/api/v1/workspaces", json={"name": "Other"}, headers=alice)
    other_id = other.json()["id"]
    find(api, alice, workspace_id, "cat")
    find(api, alice, other_id, "dog")

    params = {"workspace_id": workspace_id}
    assert api.delete(URL, params=params, headers=alice).status_code == 204
    assert history(api, alice, workspace_id).json() == []
    assert len(history(api, alice, other_id).json()) == 1

    # Deleting a workspace deletes its history too.
    api.delete(f"/api/v1/workspaces/{other_id}", headers=alice)
    assert db.scalar(select(func.count()).select_from(RetrievalLog)) == 0
