"""The API starts the job worker as a thread and stops it on shutdown."""
import threading

from fastapi.testclient import TestClient

import app.main as main
from app.workers import runner


def test_worker_thread_starts_and_stops_with_api(monkeypatch):
    started, stopped = threading.Event(), threading.Event()

    def fake_run_forever(stop):
        started.set()
        stop.wait(10)
        stopped.set()

    monkeypatch.setattr(runner, "run_forever", fake_run_forever)
    monkeypatch.setattr(main.settings, "run_worker_in_api", True)
    with TestClient(main.app):
        assert started.wait(2)
        assert any(t.name == "hireloop-worker" and t.is_alive() for t in threading.enumerate())
    assert stopped.wait(2)


def test_worker_disabled(monkeypatch):
    monkeypatch.setattr(main.settings, "run_worker_in_api", False)
    with TestClient(main.app):
        assert not any(t.name == "hireloop-worker" for t in threading.enumerate())
