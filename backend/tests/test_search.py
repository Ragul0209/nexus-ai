"""These tests need Qdrant running: docker compose up -d"""

import json
import uuid
from contextlib import nullcontext

import numpy as np
import pytest

from app.retrieval import embeddings, vector_store
from app.retrieval.embeddings import VECTOR_SIZE
from app.services import indexing_service
from tests.test_documents import (  # noqa: F401  (workspace_id is a fixture)
    URL as DOCUMENTS_URL,
    list_chunks,
    make_text,
    upload,
    workspace_id,
)

pytestmark = pytest.mark.usefixtures("qdrant")
URL = "/api/v1/search"


@pytest.fixture
def index(db):
    return lambda: indexing_service.process_waiting(lambda: nullcontext(db))


@pytest.fixture
def fast_embeddings(monkeypatch):
    """Every text gets the same vector, so every chunk matches."""

    def embed(texts):
        return np.ones((len(texts), VECTOR_SIZE), dtype=np.float32)

    monkeypatch.setattr(embeddings, "embed_documents", embed)


def ask(api, user, workspace_id, question="anything", **extra):
    """Searches by meaning unless a test chooses another method."""
    body = {"workspace_id": workspace_id, "question": question, "method": "dense"}
    body.update(extra)
    return api.post(URL, json=body, headers=user)


def contents(response):
    assert response.status_code == 200
    return [result["content"] for result in response.json()["results"]]


def test_real_question_finds_the_right_file_and_place(
    api, alice, workspace_id, index
):
    login = upload(
        api, alice, workspace_id, "login.md",
        b"# Accounts\nUsers log in with their email and password.",
    ).json()
    upload(api, alice, workspace_id, "backup.md", b"Backups run every night.")
    upload(api, alice, workspace_id, "fruit.txt", b"Bananas contain potassium.")
    index()

    response = ask(api, alice, workspace_id, "How do I sign in?")

    results = response.json()["results"]
    assert len(results) == 3
    scores = [result["score"] for result in results]
    assert scores == sorted(scores, reverse=True)
    [chunk] = list_chunks(api, alice, login).json()
    best = results[0]
    assert best["file_name"] == "login.md"
    assert best["document_id"] == login["id"]
    assert best["chunk_id"] == chunk["id"]
    assert best["content"] == chunk["content"]
    assert (best["start_line"], best["end_line"], best["page_number"]) == (1, 2, None)


@pytest.mark.usefixtures("fast_embeddings")
class TestRules:
    def test_only_the_chosen_workspace_is_searched(
        self, api, alice, bob, workspace_id, index
    ):
        bobs = api.post(
            "/api/v1/workspaces", json={"name": "Bob"}, headers=bob
        ).json()["id"]
        upload(api, alice, workspace_id, data=b"from alice")
        upload(api, bob, bobs, data=b"from bob")
        index()

        assert contents(ask(api, alice, workspace_id)) == ["from alice"]
        assert contents(ask(api, bob, bobs)) == ["from bob"]
        not_yours = ask(api, bob, workspace_id)
        missing = ask(api, bob, str(uuid.uuid4()))
        assert not_yours.status_code == missing.status_code == 404
        assert not_yours.json() == missing.json()

    def test_postgresql_also_checks_the_workspace(
        self, api, alice, bob, workspace_id
    ):
        """Even a vector saved under the wrong workspace shows nothing."""
        bobs = api.post(
            "/api/v1/workspaces", json={"name": "Bob"}, headers=bob
        ).json()["id"]
        document = upload(api, bob, bobs, data=b"from bob").json()
        [chunk] = list_chunks(api, bob, document).json()
        vector_store.save_vectors(
            uuid.UUID(workspace_id), uuid.uuid4(), uuid.uuid4(),
            [uuid.UUID(chunk["id"])], np.ones((1, VECTOR_SIZE)),
        )
        assert contents(ask(api, alice, workspace_id)) == []

    def test_deleted_and_replaced_text_is_never_shown(
        self, api, alice, workspace_id, index
    ):
        deleted = upload(api, alice, workspace_id, "a.txt", b"deleted").json()
        upload(api, alice, workspace_id, "b.txt", b"old")
        upload(api, alice, workspace_id, "c.txt", b"kept")
        index()
        api.delete(f"{DOCUMENTS_URL}/{deleted['id']}", headers=alice)
        upload(api, alice, workspace_id, "b.txt", b"new")

        # The worker has not run yet, so Qdrant still has the old vectors.
        assert contents(ask(api, alice, workspace_id, limit=1)) == ["kept"]
        index()
        assert set(contents(ask(api, alice, workspace_id))) == {"kept", "new"}

    def test_limit(self, api, alice, workspace_id, index):
        upload(api, alice, workspace_id, data=make_text("some", 1000))
        index()
        assert len(contents(ask(api, alice, workspace_id))) == 5
        assert len(contents(ask(api, alice, workspace_id, limit=2))) == 2

    def test_empty_workspace_gives_no_results(self, api, alice, workspace_id):
        assert contents(ask(api, alice, workspace_id)) == []

    def test_qdrant_not_running_gives_503(
        self, api, alice, workspace_id, monkeypatch
    ):
        def broken(*args):
            raise vector_store.VectorStoreError("secret detail")

        monkeypatch.setattr(vector_store, "search_vectors", broken)
        response = ask(api, alice, workspace_id)
        assert response.status_code == 503
        assert "secret" not in response.text

    @pytest.mark.parametrize(
        "bad",
        [
            {"question": "   "},
            {"question": "x" * 1001},
            {"question": "\ud800"},  # half of a character
            {"limit": 0},
            {"limit": 21},
            {"workspace_id": "not-an-id"},
        ],
    )
    def test_invalid_input_returns_422(self, api, alice, workspace_id, bad):
        body = {"workspace_id": workspace_id, "question": "ok", **bad}
        # json.dumps can write half a character; the test client's json= cannot.
        response = api.post(URL, content=json.dumps(body), headers=alice)
        assert response.status_code == 422

    def test_needs_a_token(self, api, workspace_id):
        assert ask(api, None, workspace_id).status_code == 401
