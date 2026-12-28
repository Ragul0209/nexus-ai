import uuid

import pytest

from app.core.security import create_access_token
from app.models import User, Workspace

URL = "/api/v1/workspaces"


@pytest.fixture
def new_user(db):
    """Create a user and return the headers that log them in."""

    def create(email):
        user = User(username="Dev", email=email, password_hash="not-a-real-hash")
        db.add(user)
        db.commit()
        return {"Authorization": f"Bearer {create_access_token(user.id)}"}

    return create


@pytest.fixture
def alice(new_user):
    return new_user("alice@example.com")


@pytest.fixture
def bob(new_user):
    return new_user("bob@example.com")


def create(api, user, name="Docs", **extra):
    return api.post(URL, json={"name": name} | extra, headers=user)


def names(api, user):
    return {workspace["name"] for workspace in api.get(URL, headers=user).json()}


def test_create_list_view_and_delete(api, alice):
    created = create(api, alice, "  Backend Docs ", description="Line 1\nLine 2")
    assert created.status_code == 201
    workspace = created.json()
    assert workspace["name"] == "Backend Docs"  # outer spaces removed
    assert workspace["description"] == "Line 1\nLine 2"

    assert api.get(URL, headers=alice).json() == [workspace]
    one = f"{URL}/{workspace['id']}"
    assert api.get(one, headers=alice).json() == workspace

    assert api.delete(one, headers=alice).status_code == 204
    assert api.get(one, headers=alice).status_code == 404
    assert api.get(URL, headers=alice).json() == []


def test_users_only_list_their_own_workspaces(api, alice, bob):
    create(api, alice, "Alice Docs")
    create(api, bob, "Bob Docs")

    assert names(api, alice) == {"Alice Docs"}
    assert names(api, bob) == {"Bob Docs"}


@pytest.mark.parametrize("method", ["GET", "DELETE"])
def test_someone_elses_workspace_looks_like_a_missing_one(api, alice, bob, method):
    alices = f"{URL}/{create(api, alice).json()['id']}"

    not_yours = api.request(method, alices, headers=bob)
    missing = api.request(method, f"{URL}/{uuid.uuid4()}", headers=bob)

    assert not_yours.status_code == missing.status_code == 404
    assert not_yours.json() == missing.json()
    assert api.get(alices, headers=alice).status_code == 200  # still there


def test_owner_in_the_request_is_ignored(api, db, alice, bob):
    bob_id = db.query(User).filter_by(email="bob@example.com").one().id
    response = create(api, alice, owner_id=str(bob_id))

    workspace = db.get(Workspace, uuid.UUID(response.json()["id"]))
    assert workspace.owner.email == "alice@example.com"
    assert names(api, bob) == set()


def test_name_must_be_unique_per_user(api, alice, bob):
    assert create(api, alice).status_code == 201
    assert create(api, alice).status_code == 409
    assert create(api, bob).status_code == 201


@pytest.mark.parametrize(
    "data",
    [
        {"name": "   "},
        {"name": "x" * 101},
        {"name": "a\x00b"},
        {"name": "Docs", "description": "a\x00b"},
        {"name": "Docs", "description": "x" * 2001},
        {},
    ],
)
def test_invalid_input_returns_422(api, alice, data):
    assert api.post(URL, json=data, headers=alice).status_code == 422


@pytest.mark.parametrize(
    ("method", "path"),
    [("POST", ""), ("GET", ""), ("GET", f"/{uuid.uuid4()}"), ("DELETE", f"/{uuid.uuid4()}")],
)
def test_every_endpoint_needs_a_token(api, method, path):
    assert api.request(method, URL + path).status_code == 401
