"""Step 1 tests: /health answers, /me rejects bad tokens and accepts good ones."""
import time


def test_health_returns_ok(client):
    res = client.get("/api/v1/health")
    assert res.status_code == 200
    assert res.json() == {"status": "ok"}


def test_me_rejects_missing_token(client):
    res = client.get("/api/v1/me")
    assert res.status_code == 401
    assert res.json()["error"]["code"] == "UNAUTHORIZED"


def test_me_rejects_wrong_signature(client):
    import jwt

    bad = jwt.encode({"sub": "x", "aud": "authenticated"}, "other-secret-that-is-at-least-32-bytes", algorithm="HS256")
    res = client.get("/api/v1/me", headers={"Authorization": f"Bearer {bad}"})
    assert res.status_code == 401


def test_me_rejects_wrong_audience(client, make_token):
    res = client.get("/api/v1/me", headers={"Authorization": f"Bearer {make_token(aud='anon')}"})
    assert res.status_code == 401


def test_me_rejects_expired_token(client, make_token):
    token = make_token(exp=int(time.time()) - 60)
    res = client.get("/api/v1/me", headers={"Authorization": f"Bearer {token}"})
    assert res.status_code == 401


def test_me_accepts_valid_token(client, make_token):
    res = client.get("/api/v1/me", headers={"Authorization": f"Bearer {make_token()}"})
    assert res.status_code == 200
    assert res.json() == {"id": "11111111-2222-3333-4444-555555555555", "email": "a@b.com"}
