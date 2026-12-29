"""These tests need Qdrant running: docker compose up -d"""

import uuid
from contextlib import nullcontext
from threading import Event

import numpy as np
import pytest
from fastapi.testclient import TestClient
from sqlalchemy.exc import OperationalError

from app.core.config import settings
from app.main import app
from app.models import Chunk, DocumentVersion, VectorDeletion
from app.retrieval import embeddings, vector_store
from app.retrieval.embeddings import VECTOR_SIZE
from app.retrieval.vector_store import VectorStoreError, search_vectors
from app.services import indexing_service
from tests.test_documents import (  # noqa: F401  (workspace_id is a fixture)
    URL,
    list_chunks,
    make_text,
    upload,
    workspace_id,
)

pytestmark = pytest.mark.usefixtures("qdrant")
QUESTION = np.ones(VECTOR_SIZE, dtype=np.float32)


@pytest.fixture(autouse=True)
def fast_embeddings(monkeypatch):
    """The real model is slow, and test_embeddings.py already tests it."""

    def embed(texts):
        return np.random.default_rng(0).random((len(texts), VECTOR_SIZE))

    monkeypatch.setattr(embeddings, "embed_documents", embed)


@pytest.fixture
def index(db):
    """Do the worker's job now, inside the test's own database session."""
    return lambda: indexing_service.process_waiting(lambda: nullcontext(db))


def break_qdrant(patch):
    def broken(*args, **kwargs):
        raise VectorStoreError("stopped")

    for name in (
        "save_vectors", "delete_document_vectors", "delete_workspace_vectors"
    ):
        patch.setattr(vector_store, name, broken)


def after_first_save(monkeypatch, action):
    """Run the action once, just after the first group of vectors is saved."""
    save = vector_store.save_vectors
    actions = [action]

    def save_then_act(*args):
        save(*args)
        if actions:
            actions.pop()()

    monkeypatch.setattr(vector_store, "save_vectors", save_then_act)


def statuses(api, user, document):
    versions = api.get(f"{URL}/{document['id']}", headers=user).json()["versions"]
    return [version["status"] for version in versions]


def vector_ids(workspace_id):
    matches = search_vectors(uuid.UUID(workspace_id), QUESTION, limit=1000)
    return {str(match.chunk_id) for match in matches}


def chunk_ids(api, user, document):
    return {c["id"] for c in list_chunks(api, user, document, limit=200).json()}


def long_text(word):
    return make_text(word, 1000)  # more than one group of chunks


def test_upload_waits_and_then_every_chunk_is_indexed(
    api, alice, workspace_id, index
):
    document = upload(api, alice, workspace_id, data=long_text("some")).json()
    assert statuses(api, alice, document) == ["chunked"]
    assert vector_ids(workspace_id) == set()

    index()

    assert statuses(api, alice, document) == ["indexed"]
    expected = chunk_ids(api, alice, document)
    assert len(expected) > indexing_service.CHUNKS_PER_STEP
    assert vector_ids(workspace_id) == expected


def test_new_version_replaces_the_old_vectors(api, alice, workspace_id, index):
    upload(api, alice, workspace_id, data=long_text("old"))
    index()
    document = upload(api, alice, workspace_id, data=b"new text").json()
    index()

    assert statuses(api, alice, document) == ["indexed", "replaced"]
    assert vector_ids(workspace_id) == chunk_ids(api, alice, document)


def test_failure_is_reported_and_can_be_tried_again(
    api, alice, workspace_id, index, monkeypatch
):
    document = upload(api, alice, workspace_id).json()
    with monkeypatch.context() as patch:
        break_qdrant(patch)
        index()
    assert statuses(api, alice, document) == ["failed"]
    index()  # it does not try again by itself
    assert statuses(api, alice, document) == ["failed"]

    response = api.post(f"{URL}/{document['id']}/reindex", headers=alice)
    assert response.status_code == 202
    assert response.json()["versions"][0]["status"] == "chunked"
    index()
    assert statuses(api, alice, document) == ["indexed"]
    assert vector_ids(workspace_id) == chunk_ids(api, alice, document)


def test_one_failing_document_does_not_stop_the_next(
    api, alice, workspace_id, index, monkeypatch
):
    embed = embeddings.embed_documents

    def fail_on_bad(texts):
        if "bad" in texts[0]:
            raise RuntimeError("model failed")
        return embed(texts)

    monkeypatch.setattr(embeddings, "embed_documents", fail_on_bad)
    bad = upload(api, alice, workspace_id, "bad.txt", b"bad").json()
    good = upload(api, alice, workspace_id, "good.txt", b"good").json()
    index()
    assert statuses(api, alice, bad) == ["failed"]
    assert statuses(api, alice, good) == ["indexed"]


def test_work_interrupted_by_a_restart_is_finished(
    api, alice, workspace_id, index, monkeypatch
):
    document = upload(api, alice, workspace_id, data=long_text("some")).json()
    stop = Event()
    monkeypatch.setattr(indexing_service, "_stop", stop)
    after_first_save(monkeypatch, stop.set)
    index()
    assert statuses(api, alice, document) == ["indexing"]
    assert len(vector_ids(workspace_id)) == indexing_service.CHUNKS_PER_STEP

    stop.clear()
    index()
    assert statuses(api, alice, document) == ["indexed"]
    assert vector_ids(workspace_id) == chunk_ids(api, alice, document)


@pytest.mark.parametrize("what", ["document", "workspace"])
def test_deleting_removes_only_its_own_vectors(
    api, alice, workspace_id, index, what
):
    other = api.post(
        "/api/v1/workspaces", json={"name": "Other"}, headers=alice
    ).json()["id"]
    document = upload(api, alice, workspace_id).json()
    kept = upload(api, alice, other).json()
    index()

    url = {
        "document": f"{URL}/{document['id']}",
        "workspace": f"/api/v1/workspaces/{workspace_id}",
    }[what]
    assert api.delete(url, headers=alice).status_code == 204
    index()

    assert vector_ids(workspace_id) == set()
    assert vector_ids(other) == chunk_ids(api, alice, kept) != set()


def test_vectors_are_deleted_later_if_qdrant_was_off(
    api, db, alice, workspace_id, index, monkeypatch
):
    document = upload(api, alice, workspace_id).json()
    index()
    with monkeypatch.context() as patch:
        break_qdrant(patch)
        url = f"{URL}/{document['id']}"
        assert api.delete(url, headers=alice).status_code == 204
        index()
    assert db.query(VectorDeletion).count() == 1
    assert len(vector_ids(workspace_id)) == 1

    index()
    assert db.query(VectorDeletion).count() == 0
    assert vector_ids(workspace_id) == set()


def test_document_deleted_while_being_indexed(
    api, db, alice, workspace_id, index, monkeypatch
):
    document = upload(api, alice, workspace_id, data=long_text("some")).json()
    url = f"{URL}/{document['id']}"
    after_first_save(monkeypatch, lambda: api.delete(url, headers=alice))
    index()
    assert vector_ids(workspace_id) == set()
    assert db.query(DocumentVersion).count() == 0


def test_document_replaced_while_being_indexed(
    api, alice, workspace_id, index, monkeypatch
):
    document = upload(api, alice, workspace_id, data=long_text("old")).json()
    after_first_save(
        monkeypatch, lambda: upload(api, alice, workspace_id, data=b"new")
    )
    index()
    assert statuses(api, alice, document) == ["indexed", "replaced"]
    assert vector_ids(workspace_id) == chunk_ids(api, alice, document)


def test_reindex_is_private_and_needs_chunks(api, db, alice, bob, workspace_id):
    document = upload(api, alice, workspace_id).json()
    url = f"{URL}/{document['id']}/reindex"
    assert api.post(url).status_code == 401
    assert api.post(url, headers=bob).status_code == 404

    db.query(Chunk).delete()
    db.commit()
    assert api.post(url, headers=alice).status_code == 409


def test_worker_runs_with_the_app_and_survives_errors(monkeypatch):
    calls = []
    called_twice = Event()

    def broken(new_session):
        calls.append(new_session)
        if len(calls) == 2:
            called_twice.set()
        raise OperationalError("select", {}, Exception("database is down"))

    monkeypatch.setattr(settings, "INDEX_IN_BACKGROUND", True)
    monkeypatch.setattr(indexing_service, "CHECK_SECONDS", 0.05)
    monkeypatch.setattr(indexing_service, "process_waiting", broken)
    monkeypatch.setattr(indexing_service, "_stop", Event())
    threads = []
    start = indexing_service.start_worker
    monkeypatch.setattr(
        indexing_service, "start_worker", lambda: threads.append(start()) or threads[0]
    )
    with TestClient(app):
        assert called_twice.wait(5)
    assert not threads[0].is_alive()  # it stops together with the app
