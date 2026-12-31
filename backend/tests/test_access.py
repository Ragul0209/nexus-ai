"""Every address of the API: is a login needed, and is it closed to other users?

The list of addresses comes from the app itself. So a new one that forgets the
login, or that nobody thought about here, makes a test fail.
"""

import uuid

import pytest

from app.main import app
from app.models import Conversation, User
from tests.test_documents import list_documents, upload, workspace_id  # noqa: F401  (fixture)

API = "/api/v1"
PUBLIC = {
    "GET /",
    "GET /health",
    "GET /db-health",
    f"POST {API}/auth/register",
    f"POST {API}/auth/login",
}
# These only ever use the logged-in user, or no stored data at all.
WITHOUT_AN_ID = {
    f"GET {API}/auth/me",
    f"GET {API}/dashboard",
    f"GET {API}/workspaces",
    f"POST {API}/workspaces",
    f"POST {API}/engineering/analyse-schema",
    f"GET {API}/evaluation/results",
}
# "ws", "doc" and "conv" are replaced by the IDs of Alice's things.
IN_WORKSPACE = {"params": {"workspace_id": "ws"}}
WITH_AN_ID = {
    f"GET {API}/workspaces/{{workspace_id}}": {},
    f"DELETE {API}/workspaces/{{workspace_id}}": {},
    f"POST {API}/documents/upload": IN_WORKSPACE | {"files": {"file": ("b.txt", b"x")}},
    f"GET {API}/documents": IN_WORKSPACE,
    f"GET {API}/documents/{{document_id}}": {},
    f"DELETE {API}/documents/{{document_id}}": {},
    f"GET {API}/documents/{{document_id}}/chunks": {},
    f"GET {API}/documents/{{document_id}}/symbols": {},
    f"POST {API}/documents/{{document_id}}/reindex": {},
    f"POST {API}/search": {"json": {"workspace_id": "ws", "question": "x"}},
    f"GET {API}/search/history": IN_WORKSPACE,
    f"DELETE {API}/search/history": IN_WORKSPACE,
    f"POST {API}/chat": {"json": {"workspace_id": "ws", "question": "x"}},
    f"GET {API}/conversations": IN_WORKSPACE,
    f"GET {API}/conversations/{{conversation_id}}": {},
    f"PATCH {API}/conversations/{{conversation_id}}": {"json": {"title": "x"}},
    f"DELETE {API}/conversations/{{conversation_id}}": {},
    f"POST {API}/engineering/debug": {"json": {"workspace_id": "ws", "problem": "x"}},
    f"POST {API}/engineering/explain-code": {
        "json": {"document_id": "doc", "symbol": "f"}
    },
}
ALL = {
    f"{method.upper()} {path}"
    for path, methods in app.openapi()["paths"].items()
    for method in methods
}


def send(api, operation, ids, headers=None, **request):
    method, path = operation.split(" ")
    path = path.format(
        workspace_id=ids["ws"], document_id=ids["doc"], conversation_id=ids["conv"]
    )
    for part in ("params", "json"):
        if part in request:
            values = request[part].items()
            request[part] = {key: ids.get(value, value) for key, value in values}
    return api.request(method, path, headers=headers, **request)


def test_every_address_was_thought_about():
    assert ALL == PUBLIC | WITHOUT_AN_ID | set(WITH_AN_ID)


@pytest.mark.parametrize("operation", sorted(ALL - PUBLIC))
def test_login_is_needed(client, operation):
    ids = dict.fromkeys(("ws", "doc", "conv"), uuid.uuid4())
    assert send(client, operation, ids).status_code == 401
    wrong = {"Authorization": "Bearer not.a.token"}
    assert send(client, operation, ids, wrong).status_code == 401


@pytest.fixture
def alices(api, db, alice, workspace_id):
    document = upload(api, alice, workspace_id, "a.py", b"def f():\n    pass\n")
    owner = db.query(User).filter_by(email="alice@example.com").one()
    conversation = Conversation(
        workspace_id=uuid.UUID(workspace_id), user_id=owner.id, title="Private"
    )
    db.add(conversation)
    db.commit()
    return {
        "ws": workspace_id,
        "doc": document.json()["id"],
        "conv": str(conversation.id),
    }


@pytest.mark.parametrize("operation", sorted(WITH_AN_ID))
def test_other_users_get_the_same_answer_as_for_nothing(
    api, alice, bob, alices, operation
):
    request = WITH_AN_ID[operation]
    not_his = send(api, operation, alices, bob, **request)
    nothing = {name: str(uuid.uuid4()) for name in alices}
    missing = send(api, operation, nothing, bob, **request)

    assert not_his.status_code == missing.status_code == 404
    assert not_his.json() == missing.json()
    # Nothing of Alice was changed or deleted.
    [document] = list_documents(api, alice, alices["ws"]).json()
    assert [version["status"] for version in document["versions"]] == ["chunked"]
    conversation = api.get(f"{API}/conversations/{alices['conv']}", headers=alice)
    assert conversation.json()["title"] == "Private"


def test_a_conversation_cannot_be_continued_by_others_or_elsewhere(
    api, alice, bob, alices
):
    bobs = api.post(f"{API}/workspaces", json={"name": "B"}, headers=bob).json()["id"]
    other = api.post(f"{API}/workspaces", json={"name": "O"}, headers=alice).json()["id"]
    body = {"question": "x", "conversation_id": alices["conv"]}
    for user, workspace in ((bob, bobs), (alice, other)):
        response = api.post(
            f"{API}/chat", json=body | {"workspace_id": workspace}, headers=user
        )
        assert response.status_code == 404
