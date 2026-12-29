"""These tests need Qdrant running: docker compose up -d"""

import uuid

import numpy as np
import pytest
from qdrant_client import QdrantClient

from app.core.config import settings
from app.retrieval import vector_store
from app.retrieval.embeddings import VECTOR_SIZE, embed_documents, embed_query
from app.retrieval.vector_store import (
    VectorStoreError,
    delete_document_vectors,
    delete_workspace_vectors,
    save_vectors,
    search_vectors,
)

pytestmark = pytest.mark.usefixtures("qdrant")


def direction(number):
    """A simple vector: 1 at one position and 0 everywhere else."""
    vector = np.zeros(VECTOR_SIZE, dtype=np.float32)
    vector[number] = 1
    return vector


def save_chunk(workspace_id, vector, document_id=None, version_id=None):
    chunk_id = uuid.uuid4()
    save_vectors(
        workspace_id,
        document_id or uuid.uuid4(),
        version_id or uuid.uuid4(),
        [chunk_id],
        np.array([vector]),
    )
    return chunk_id


def found(workspace_id, vector=None):
    query = direction(0) if vector is None else vector
    return {match.chunk_id for match in search_vectors(workspace_id, query)}


def test_most_similar_chunk_comes_first():
    workspace = uuid.uuid4()
    far = save_chunk(workspace, direction(1))
    near = save_chunk(workspace, direction(0))

    matches = search_vectors(workspace, direction(0))

    assert [match.chunk_id for match in matches] == [near, far]
    assert matches[0].score == pytest.approx(1)
    assert matches[1].score == pytest.approx(0)


def test_limit():
    workspace = uuid.uuid4()
    for number in range(3):
        save_chunk(workspace, direction(number))
    assert len(search_vectors(workspace, direction(0), limit=2)) == 2


def test_search_never_returns_another_workspaces_chunks():
    alice, bob = uuid.uuid4(), uuid.uuid4()
    alices_chunk = save_chunk(alice, direction(1))
    # Bob's chunk matches the question perfectly; Alice's does not match at all.
    bobs_chunk = save_chunk(bob, direction(0))

    assert found(alice) == {alices_chunk}
    assert found(bob) == {bobs_chunk}
    assert found(uuid.uuid4()) == set()


def test_saving_again_replaces_the_vector():
    workspace, document, version, chunk = (uuid.uuid4() for _ in range(4))
    for vector in (direction(0), direction(1)):
        save_vectors(workspace, document, version, [chunk], np.array([vector]))

    matches = search_vectors(workspace, direction(1))
    assert [match.chunk_id for match in matches] == [chunk]
    assert matches[0].score == pytest.approx(1)


def test_delete_document_leaves_other_documents():
    workspace, document = uuid.uuid4(), uuid.uuid4()
    save_chunk(workspace, direction(0), document)
    other = save_chunk(workspace, direction(0))

    delete_document_vectors(document)

    assert found(workspace) == {other}


def test_delete_only_old_versions():
    workspace, document, new_version = (uuid.uuid4() for _ in range(3))
    save_chunk(workspace, direction(0), document)
    current = save_chunk(workspace, direction(0), document, new_version)
    other_document = save_chunk(workspace, direction(0))

    delete_document_vectors(document, keep_version_id=new_version)

    assert found(workspace) == {current, other_document}


def test_delete_workspace_leaves_other_workspaces():
    alice, bob = uuid.uuid4(), uuid.uuid4()
    save_chunk(alice, direction(0))
    bobs_chunk = save_chunk(bob, direction(0))

    delete_workspace_vectors(alice)

    assert found(alice) == set()
    assert found(bob) == {bobs_chunk}


def test_number_of_chunks_and_vectors_must_match():
    ids = [uuid.uuid4() for _ in range(5)]
    with pytest.raises(ValueError):
        save_vectors(*ids[:3], ids[3:], np.array([direction(0)]))


def test_saving_nothing_is_allowed():
    save_vectors(*(uuid.uuid4() for _ in range(3)), [], np.empty((0, VECTOR_SIZE)))


def test_qdrant_refusing_a_request_is_reported():
    with pytest.raises(VectorStoreError):
        search_vectors(uuid.uuid4(), np.ones(3))  # must be 384 numbers


def test_qdrant_not_running_is_reported(monkeypatch):
    # Nothing listens on port 1, so this acts like a stopped Qdrant.
    stopped = QdrantClient(
        url="http://127.0.0.1:1", timeout=2, check_compatibility=False
    )
    monkeypatch.setattr(vector_store, "_client", lambda: stopped)
    with pytest.raises(VectorStoreError):
        search_vectors(uuid.uuid4(), direction(0))


def test_tests_never_use_the_real_collection():
    assert settings.QDRANT_COLLECTION == "nexus_knowledge_test"


def test_real_question_finds_the_right_passage():
    workspace = uuid.uuid4()
    texts = [
        "Users log in with their email and password.",
        "The database is backed up every night.",
        "Bananas are rich in potassium.",
    ]
    chunk_ids = [uuid.uuid4() for _ in texts]
    save_vectors(
        workspace, uuid.uuid4(), uuid.uuid4(), chunk_ids, embed_documents(texts)
    )

    matches = search_vectors(workspace, embed_query("How do I sign in?"))

    assert matches[0].chunk_id == chunk_ids[0]
