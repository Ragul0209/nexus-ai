import uuid
from datetime import UTC, datetime, timedelta

import jwt
import pytest

from app.core.config import settings
from app.core.security import create_access_token
from app.models import User

PASSWORD = "correct-horse-battery"
REGISTER = "/api/v1/auth/register"
LOGIN = "/api/v1/auth/login"
ME = "/api/v1/auth/me"


def register(api, **changes):
    data = {"username": "Dev", "email": "dev@example.com", "password": PASSWORD}
    return api.post(REGISTER, json=data | changes)


def login(api, email="dev@example.com", password=PASSWORD):
    return api.post(LOGIN, data={"username": email, "password": password})


def get_me(api, token):
    return api.get(ME, headers={"Authorization": f"Bearer {token}"})


def make_token(key=None, **changes):
    now = datetime.now(UTC)
    payload = {"sub": str(uuid.uuid4()), "exp": now + timedelta(minutes=5)} | changes
    payload = {k: v for k, v in payload.items() if v is not None}
    key = key or settings.JWT_SECRET_KEY.get_secret_value()
    return jwt.encode(payload, key, algorithm="HS256")


def test_register_login_and_me(api):
    created = register(api)
    assert created.status_code == 201
    assert set(created.json()) == {"id", "username", "email", "created_at"}

    logged_in = login(api)
    assert logged_in.status_code == 200
    assert logged_in.json()["token_type"] == "bearer"

    me = get_me(api, logged_in.json()["access_token"])
    assert me.status_code == 200
    assert me.json() == created.json()


def test_password_is_stored_only_as_a_hash(api, db):
    register(api)
    register(api, email="other@example.com")

    first, second = (user.password_hash for user in db.query(User).all())
    assert first.startswith("$argon2id$")
    assert PASSWORD not in first
    assert first != second  # same password, different salt


def test_duplicate_email_returns_409(api):
    assert register(api).status_code == 201
    assert register(api, email="DEV@Example.com").status_code == 409


def test_login_ignores_email_case(api):
    register(api, email="Dev@Example.com")
    assert login(api, email="dEV@example.COM").status_code == 200


@pytest.mark.parametrize(
    "changes",
    [
        {"password": "short7!"},
        {"password": "x" * 129},
        {"email": "not-an-email"},
        {"username": "   "},
        {"username": "a\x00b"},
    ],
)
def test_invalid_registration_returns_422(api, changes):
    assert register(api, **changes).status_code == 422


def test_validation_error_does_not_send_the_password_back(api):
    assert "short7!" not in register(api, password="short7!").text
    assert PASSWORD not in api.post(REGISTER, json={"password": PASSWORD}).text


def test_wrong_password_and_unknown_email_look_the_same(api):
    register(api)
    wrong_password = login(api, password="wrong-password")
    unknown_email = login(api, email="nobody@example.com")

    assert wrong_password.status_code == unknown_email.status_code == 401
    assert wrong_password.json() == unknown_email.json()
    assert login(api, email="a\x00b").status_code == 401


def test_me_without_a_token_returns_401(api):
    assert api.get(ME).status_code == 401


def test_bad_tokens_return_401(api):
    user_id = register(api).json()["id"]
    assert get_me(api, make_token(sub=user_id)).status_code == 200  # valid baseline

    expired = datetime.now(UTC) - timedelta(minutes=1)
    valid_payload = {"sub": user_id, "exp": datetime.now(UTC) + timedelta(minutes=5)}
    bad_tokens = {
        "garbage": "not-a-token",
        "expired": make_token(sub=user_id, exp=expired),
        "no expiry": make_token(sub=user_id, exp=None),
        "wrong key": make_token(sub=user_id, key="another-key-" * 4),
        "unsigned": jwt.encode(valid_payload, None, algorithm="none"),
        "bad user id": make_token(sub="not-a-uuid"),
    }
    for name, token in bad_tokens.items():
        assert get_me(api, token).status_code == 401, name


def test_changing_the_user_id_in_a_token_breaks_it(api):
    victim_id = register(api).json()["id"]
    header, _, signature = create_access_token(uuid.uuid4()).split(".")
    victim_payload = make_token(sub=victim_id).split(".")[1]

    assert get_me(api, f"{header}.{victim_payload}.{signature}").status_code == 401


def test_token_of_a_deleted_user_returns_401(api, db):
    user_id = uuid.UUID(register(api).json()["id"])
    db.delete(db.get(User, user_id))
    db.commit()

    assert get_me(api, create_access_token(user_id)).status_code == 401
