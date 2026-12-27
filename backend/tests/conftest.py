import os

import pytest
from fastapi.testclient import TestClient

from . import fake_ollama


@pytest.fixture(scope="session")
def ai_server():
    server = fake_ollama.start()
    yield f"http://127.0.0.1:{server.server_port}"
    server.shutdown()


@pytest.fixture
def app(tmp_path, ai_server, monkeypatch):
    from app import config, db, security

    monkeypatch.setenv("KNOWVIYA_DATA_DIR", str(tmp_path))
    monkeypatch.setenv("KNOWVIYA_AI_BASE_URL", ai_server)
    monkeypatch.setenv("KNOWVIYA_AI_MODEL", fake_ollama.MODEL)
    # set TEST_DATABASE_URL to run the same suite against PostgreSQL
    monkeypatch.setenv("KNOWVIYA_DATABASE_URL", os.environ.get("TEST_DATABASE_URL", ""))
    for cached in (config.get_settings, db.get_engine, db.session_factory):
        cached.cache_clear()
    security._hits.clear()
    from app.main import app, migrate

    if os.environ.get("TEST_DATABASE_URL"):
        migrate()
        with db.get_engine().begin() as connection:
            for table in reversed(db.Base.metadata.sorted_tables):
                connection.execute(table.delete())
    fake_ollama.requests_seen.clear()
    yield app
    db.get_engine().dispose()


@pytest.fixture
def make_client(app):
    opened = []

    def make(email: str | None = "learner@example.com") -> TestClient:
        client = TestClient(app, headers={"X-Knowviya": "1"})
        client.__enter__()
        opened.append(client)
        if email:
            body = {"email": email, "name": "Test", "password": "test-password-123"}
            assert client.post("/api/auth/register", json=body).status_code == 201
        return client

    yield make
    for client in opened:
        client.__exit__(None, None, None)


@pytest.fixture
def client(make_client):
    return make_client()
