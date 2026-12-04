"""Shared test setup: a fixed JWT secret and no real database needed for unit tests."""
import os

os.environ["SUPABASE_JWT_SECRET"] = "test-secret"
os.environ.setdefault("SUPABASE_JWT_AUDIENCE", "authenticated")

import jwt  # noqa: E402
import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.core.config import get_settings  # noqa: E402
from app.core.db import get_db  # noqa: E402
from app.main import app  # noqa: E402

get_settings.cache_clear()


class _FakeSession:
    def execute(self, *_args, **_kwargs):
        return None

    def close(self):
        pass


@pytest.fixture
def client():
    app.dependency_overrides[get_db] = lambda: _FakeSession()
    yield TestClient(app)
    app.dependency_overrides.clear()


@pytest.fixture
def make_token():
    def _make(sub="11111111-2222-3333-4444-555555555555", email="a@b.com", **extra):
        claims = {"sub": sub, "email": email, "aud": "authenticated", **extra}
        return jwt.encode(claims, "test-secret", algorithm="HS256")

    return _make
