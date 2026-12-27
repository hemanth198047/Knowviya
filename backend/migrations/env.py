from alembic import context

from app import models  # noqa: F401  (registers tables)
from app.db import Base, get_engine


def foreign_keys(connection, state: str) -> None:
    connection.exec_driver_sql(f"PRAGMA foreign_keys={state}")
    connection.commit()  # the setting is ignored inside a transaction


with get_engine().connect() as connection:
    sqlite = connection.dialect.name == "sqlite"
    # SQLite alters a table by rebuilding it; with foreign keys on, dropping the old
    # table would cascade-delete every row that refers to it.
    if sqlite:
        foreign_keys(connection, "OFF")
    try:
        context.configure(connection=connection, target_metadata=Base.metadata, render_as_batch=True)
        with context.begin_transaction():
            context.run_migrations()
    finally:
        if sqlite:
            foreign_keys(connection, "ON")
