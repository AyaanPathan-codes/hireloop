"""Shared test setup: fixed JWT secret and an in-memory SQLite database (no Supabase needed)."""
import os

os.environ["SUPABASE_JWT_SECRET"] = "test-secret-that-is-at-least-32-bytes"
os.environ.setdefault("SUPABASE_JWT_AUDIENCE", "authenticated")
os.environ["SUPABASE_SERVICE_ROLE_KEY"] = ""  # tests never touch real storage
os.environ["LLM_PROVIDER"] = "ollama"
os.environ["RUN_WORKER_IN_API"] = "false"  # tests run jobs explicitly
os.environ["JOB_FETCH_ENABLED"] = "false"
os.environ["ADZUNA_APP_ID"] = ""
os.environ["ADZUNA_APP_KEY"] = ""

import jwt  # noqa: E402
import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import create_engine  # noqa: E402
from sqlalchemy.orm import sessionmaker  # noqa: E402
from sqlalchemy.pool import StaticPool  # noqa: E402

import app.models  # noqa: E402,F401  (registers all tables)
from app.core.config import get_settings  # noqa: E402
from app.core.db import Base, get_db  # noqa: E402
from app.main import app  # noqa: E402

get_settings.cache_clear()

USER_ID = "11111111-2222-3333-4444-555555555555"


@pytest.fixture
def db_session():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    Session = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    yield Session
    engine.dispose()


@pytest.fixture
def client(db_session):
    def _get_db():
        s = db_session()
        try:
            yield s
        finally:
            s.close()

    app.dependency_overrides[get_db] = _get_db
    yield TestClient(app)
    app.dependency_overrides.clear()


@pytest.fixture
def make_token():
    def _make(sub=USER_ID, email="a@b.com", **extra):
        claims = {"sub": sub, "email": email, "aud": "authenticated", **extra}
        return jwt.encode(claims, "test-secret-that-is-at-least-32-bytes", algorithm="HS256")

    return _make


@pytest.fixture
def auth(make_token):
    return {"Authorization": f"Bearer {make_token()}"}
