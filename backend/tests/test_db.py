"""Tests for the persistence layer: engine init, migration, session dependency.

These use a temp data dir via MYSTRAVA/CYLYTICS_DATA_DIR so the real DB is untouched.
`app.db` reads the env var at import, so we reload the module under a patched dir.
"""

import importlib

import pytest


@pytest.fixture
def fresh_db(tmp_path, monkeypatch):
    monkeypatch.setenv("CYLYTICS_DATA_DIR", str(tmp_path))
    import app.db as db

    db = importlib.reload(db)
    # Reset module-level singletons so get_engine builds against the temp dir.
    db._engine = None
    db._SessionLocal = None
    yield db
    if db._engine is not None:
        db._engine.dispose()
    importlib.reload(db)  # restore default-dir module for other tests


def test_get_engine_creates_db_and_tables(fresh_db, tmp_path):
    engine = fresh_db.get_engine()
    assert (tmp_path / "cylytics.db").exists()
    tables = set(fresh_db.Base.metadata.tables)
    assert {"activities", "streams", "best_efforts", "athlete_settings"} <= tables
    # Second call returns the cached engine.
    assert fresh_db.get_engine() is engine


def test_migration_adds_missing_sex_column(fresh_db):
    import sqlalchemy as sa

    engine = sa.create_engine(f"sqlite:///{fresh_db.DB_PATH}")
    # Simulate a pre-`sex` schema: a settings table without the column.
    with engine.begin() as conn:
        conn.exec_driver_sql(
            "CREATE TABLE athlete_settings (id INTEGER PRIMARY KEY, weight_kg REAL)"
        )
    engine.dispose()

    fresh_db._migrate(fresh_db.get_engine())

    with fresh_db.get_engine().connect() as conn:
        cols = {r[1] for r in conn.exec_driver_sql("PRAGMA table_info(athlete_settings)")}
    assert "sex" in cols


def test_migration_is_idempotent(fresh_db):
    fresh_db.get_engine()
    # Running twice more must not raise (column already present).
    fresh_db._migrate(fresh_db.get_engine())
    fresh_db._migrate(fresh_db.get_engine())


def test_session_dependency_yields_and_closes(fresh_db):
    gen = fresh_db.session_dependency()
    session = next(gen)
    assert session.is_active
    gen.close()  # triggers the finally: session.close()


def test_utcnow_is_naive_utc(fresh_db):
    now = fresh_db.utcnow()
    assert now.tzinfo is None
