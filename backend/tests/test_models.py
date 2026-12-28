import uuid

import pytest
from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from sqlalchemy import inspect
from sqlalchemy.exc import IntegrityError

from app.db.base import Base
from app.models import User, Workspace
from tests.conftest import migrate


def make_user(email: str = "dev@example.com") -> User:
    return User(username="dev", email=email, password_hash="not-a-real-hash")


def assert_rejected_by(db, constraint: str) -> None:
    """The commit must fail, and because of this exact database rule."""
    with pytest.raises(IntegrityError) as error:
        db.commit()
    assert error.value.orig.diag.constraint_name == constraint


def table_names(engine) -> set[str]:
    return set(inspect(engine).get_table_names()) - {"alembic_version"}


def test_migration_up_down_up(test_engine):
    every_table = set(Base.metadata.tables)
    assert table_names(test_engine) == every_table

    migrate(test_engine, "downgrade", "base")
    assert table_names(test_engine) == set()

    migrate(test_engine, "upgrade", "head")
    assert table_names(test_engine) == every_table


def test_models_match_migrations(test_engine):
    """Fails if a model changes and nobody writes a migration for it."""
    with test_engine.connect() as connection:
        context = MigrationContext.configure(connection)
        assert compare_metadata(context, Base.metadata) == []


def test_user_and_workspace_are_saved(db):
    user = make_user()
    user.workspaces.append(Workspace(name="Backend Docs"))
    db.add(user)
    db.commit()
    db.expire_all()  # force a fresh read from the database

    workspace = db.query(Workspace).one()
    assert workspace.owner.email == "dev@example.com"
    assert isinstance(workspace.id, uuid.UUID)
    assert workspace.created_at.tzinfo is not None
    assert workspace.description is None


@pytest.mark.parametrize("second_email", ["dev@example.com", "DEV@Example.com"])
def test_duplicate_email_is_rejected(db, second_email):
    db.add(make_user())
    db.commit()

    db.add(make_user(second_email))
    assert_rejected_by(db, "uq_users_email_lower")


def test_workspace_needs_an_existing_owner(db):
    db.add(Workspace(name="Orphan", owner_id=uuid.uuid4()))
    assert_rejected_by(db, "fk_workspaces_owner_id_users")


def test_same_owner_cannot_reuse_a_workspace_name(db):
    user = make_user()
    db.add(user)
    user.workspaces.append(Workspace(name="Docs"))
    db.commit()

    user.workspaces.append(Workspace(name="Docs"))
    assert_rejected_by(db, "uq_workspaces_owner_id_name")


def test_different_owners_can_use_the_same_workspace_name(db):
    for email in ("a@example.com", "b@example.com"):
        user = make_user(email)
        user.workspaces.append(Workspace(name="Docs"))
        db.add(user)
    db.commit()

    assert db.query(Workspace).filter_by(name="Docs").count() == 2


def test_user_who_owns_a_workspace_cannot_be_deleted(db):
    user = make_user()
    user.workspaces.append(Workspace(name="Docs"))
    db.add(user)
    db.commit()

    db.delete(user)
    assert_rejected_by(db, "fk_workspaces_owner_id_users")
