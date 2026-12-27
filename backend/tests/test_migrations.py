"""Upgrading must keep the data of an earlier release."""

from sqlalchemy import text

from alembic import command
from alembic.config import Config


def test_upgrade_from_phase_1_keeps_saved_results(tmp_path, monkeypatch):
    from app import config, db

    monkeypatch.setenv("KNOWVIYA_DATA_DIR", str(tmp_path))
    monkeypatch.setenv("KNOWVIYA_DATABASE_URL", "")
    for cached in (config.get_settings, db.get_engine, db.session_factory):
        cached.cache_clear()
    alembic = Config()
    alembic.set_main_option("script_location", str(config.ROOT / "backend" / "migrations"))
    command.upgrade(alembic, "0001")
    with db.get_engine().begin() as c:
        for statement in [
            "INSERT INTO users VALUES (1,'a@b.co','A','x','2026-01-01')",
            "INSERT INTO documents VALUES (1,1,'T','t.txt','txt','h',1,'ready',NULL,1,1,'2026-01-01')",
            "INSERT INTO quizzes (id,user_id,document_id,questions,model,created_at) VALUES (1,1,1,'[]','m','2026-01-01')",
            "INSERT INTO attempts VALUES (1,1,1,'[]',0,0,'2026-01-01')",
        ]:
            c.execute(text(statement))
    command.upgrade(alembic, "head")
    with db.get_engine().connect() as c:
        assert c.execute(text("SELECT count(*) FROM attempts")).scalar() == 1
        assert c.execute(text("SELECT difficulty FROM quizzes")).scalar() == "recall"
        assert c.execute(text("PRAGMA foreign_keys")).scalar() == 1
    db.get_engine().dispose()
