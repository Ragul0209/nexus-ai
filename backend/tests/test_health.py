import logging
import os
import subprocess
import sys

import pytest
from sqlalchemy import create_engine, text

from app import main
from app.core.config import BACKEND_DIR
from app.db.session import get_db


def test_health(client):
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json()["status"] == "healthy"


def test_db_health_when_connected(client):
    """Needs PostgreSQL running with the credentials in backend/.env."""
    response = client.get("/db-health")

    assert response.status_code == 200
    assert response.json() == {"database": "connected", "status": "healthy"}


def test_db_health_returns_503_when_database_is_down(client, monkeypatch, caplog):
    # Port 1 has no PostgreSQL server, so this is a real connection failure.
    broken_engine = create_engine(
        "postgresql+psycopg://user:not-a-real-password@127.0.0.1:1/none",
        connect_args={"connect_timeout": 2},
    )
    monkeypatch.setattr(main, "engine", broken_engine)

    with caplog.at_level(logging.ERROR):
        response = client.get("/db-health")

    assert response.status_code == 503
    assert response.json() == {"database": "disconnected", "status": "unhealthy"}
    assert "Database health check failed" in caplog.text
    assert "not-a-real-password" not in caplog.text


def test_get_db_releases_connection_after_an_error():
    dependency = get_db()
    session = next(dependency)
    session.execute(text("SELECT 1"))
    assert session.in_transaction()

    with pytest.raises(RuntimeError):
        dependency.throw(RuntimeError("route failed"))

    assert not session.in_transaction()


def test_env_file_is_found_from_another_folder(tmp_path):
    environment = {k: v for k, v in os.environ.items() if k != "DATABASE_URL"}
    environment["PYTHONPATH"] = str(BACKEND_DIR)

    result = subprocess.run(
        [sys.executable, "-c", "import app.core.config"],
        cwd=tmp_path,
        env=environment,
        capture_output=True,
        text=True,
    )

    assert result.returncode == 0, "Settings did not load from another folder"
