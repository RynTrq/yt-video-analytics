from datetime import datetime, timezone

import pytest
from fastapi.testclient import TestClient

pytest.importorskip("timescaledb")

from api.db.session import get_session
from main import app


class EmptyExecResult:
    def first(self):
        return None


class FakeSession:
    def __init__(self):
        self.added = []

    def add(self, obj):
        self.added.append(obj)

    def commit(self):
        return None

    def refresh(self, obj):
        obj.id = 1
        obj.time = datetime(2026, 1, 1, tzinfo=timezone.utc)

    def exec(self, query):
        return EmptyExecResult()

    def rollback(self):
        return None


def override_session():
    yield FakeSession()


def test_health_check_does_not_require_database_startup():
    client = TestClient(app, raise_server_exceptions=False)
    response = client.get("/healthz")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_create_video_event_accepts_valid_payload_and_session_header():
    app.dependency_overrides[get_session] = override_session
    try:
        client = TestClient(app, raise_server_exceptions=False)
        response = client.post(
            "/api/video-events/",
            headers={"x-session-id": "session-123", "referer": "https://example.com/watch"},
            json={
                "is_ready": True,
                "video_id": "abc123",
                "video_title": "Demo Video",
                "current_time": 42.5,
                "video_state_label": "PLAYING",
                "video_state_value": 1,
            },
        )
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 201
    body = response.json()
    assert body["video_id"] == "abc123"
    assert body["watch_session_id"] == "session-123"


def test_create_video_event_rejects_negative_current_time_before_db_work():
    app.dependency_overrides[get_session] = override_session
    try:
        client = TestClient(app, raise_server_exceptions=False)
        response = client.post(
            "/api/video-events/",
            json={
                "is_ready": True,
                "video_id": "abc123",
                "video_title": "Demo Video",
                "current_time": -1,
                "video_state_label": "PLAYING",
                "video_state_value": 1,
            },
        )
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 422
    assert response.json()["detail"][0]["loc"][-1] == "current_time"
