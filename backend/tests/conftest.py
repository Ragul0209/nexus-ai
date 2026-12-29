from collections.abc import Generator

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from qdrant_client import QdrantClient
from sqlalchemy import Engine, create_engine
from sqlalchemy.orm import Session

from app.core.config import BACKEND_DIR, LLMProvider, settings
from app.core.security import create_access_token
from app.db.session import engine as app_engine
from app.db.session import get_db
from app.main import app
from app.models import User

TEST_DATABASE = "nexus_ai_test"
TEST_COLLECTION = "nexus_knowledge_test"


def migrate(engine: Engine, direction: str, revision: str) -> None:
    """Run an Alembic upgrade or downgrade on the test database only."""
    assert engine.url.database == TEST_DATABASE
    config = Config(BACKEND_DIR / "alembic.ini")
    with engine.begin() as connection:
        config.attributes["connection"] = connection
        getattr(command, direction)(config, revision)


@pytest.fixture
def client() -> Generator[TestClient, None, None]:
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture(scope="session")
def test_engine() -> Generator[Engine, None, None]:
    """Same server and user as the app, but always the test database.

    Its tables are rebuilt from the migrations at the start of each test run.
    """
    engine = create_engine(
        app_engine.url.set(database=TEST_DATABASE),
        connect_args={"connect_timeout": 5},
    )
    migrate(engine, "downgrade", "base")
    migrate(engine, "upgrade", "head")
    yield engine
    engine.dispose()


@pytest.fixture
def db(test_engine: Engine) -> Generator[Session, None, None]:
    """A session whose work is rolled back after the test, even if committed."""
    with test_engine.connect() as connection:
        transaction = connection.begin()
        with Session(
            bind=connection, join_transaction_mode="create_savepoint"
        ) as session:
            yield session
        transaction.rollback()


@pytest.fixture
def api(db: Session) -> Generator[TestClient, None, None]:
    """A client whose requests use the test database instead of the real one."""
    app.dependency_overrides[get_db] = lambda: db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


@pytest.fixture(autouse=True)
def storage_dir(tmp_path, monkeypatch):
    """Every test stores uploads in its own temporary folder."""
    folder = tmp_path / "storage"
    monkeypatch.setattr(settings, "STORAGE_DIR", folder)
    return folder


@pytest.fixture(autouse=True)
def test_collection(monkeypatch):
    """No test can touch the real vectors or index the real database."""
    monkeypatch.setattr(settings, "INDEX_IN_BACKGROUND", False)
    monkeypatch.setattr(settings, "QDRANT_COLLECTION", TEST_COLLECTION)


@pytest.fixture(autouse=True)
def no_language_model(monkeypatch):
    """No test can send anything to Google, or wait for a slow local model."""
    monkeypatch.setattr(settings, "GEMINI_API_KEY", None)
    monkeypatch.setattr(settings, "LLM_PROVIDER", LLMProvider.OLLAMA)
    monkeypatch.setattr(settings, "OLLAMA_URL", "http://127.0.0.1:1")


@pytest.fixture(scope="session")
def qdrant() -> None:
    """Start each test run without the vectors of the previous one."""
    client = QdrantClient(url=settings.QDRANT_URL, check_compatibility=False)
    client.delete_collection(TEST_COLLECTION)
    client.close()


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
