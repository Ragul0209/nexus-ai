"""Alembic runs this file for every command that needs the database."""

from logging.config import fileConfig

from alembic import context
from sqlalchemy import Connection

import app.models  # noqa: F401  (registers every table on Base.metadata)
from app.db.base import Base
from app.db.session import engine

config = context.config


def run_migrations(connection: Connection) -> None:
    context.configure(connection=connection, target_metadata=Base.metadata)
    with context.begin_transaction():
        context.run_migrations()


if context.is_offline_mode():
    raise SystemExit("Offline mode (--sql) is not set up for this project.")

# The tests pass in a connection to nexus_ai_test. Normal commands do not,
# so they use the database configured in .env.
test_connection = config.attributes.get("connection")

if test_connection is not None:
    run_migrations(test_connection)
else:
    fileConfig(config.config_file_name, disable_existing_loggers=False)
    with engine.connect() as connection:
        run_migrations(connection)
