"""Step 9 tests: rate limiting, structured errors and response timing."""
from __future__ import annotations

import time

from fastapi.testclient import TestClient

from app.core.config import settings
from app.core.rate_limit import reset_rate_limits
from app.db.session import get_db
from app.main import app


def test_rate_limit_triggers_429(monkeypatch):
    def override_get_db():
        yield None

    app.dependency_overrides[get_db] = override_get_db
    monkeypatch.setattr(settings, "rate_limit_enabled", True)
    monkeypatch.setattr(settings, "rate_limit_requests_per_minute", 2)
    reset_rate_limits()

    try:
        client = TestClient(app)
        first = client.get("/api/v1/services")
        second = client.get("/api/v1/services")
        third = client.get("/api/v1/services")

        assert first.status_code == 401
        assert second.status_code == 401
        assert third.status_code == 429
        assert third.json()["code"] == "RATE_LIMITED"
        assert "Retry-After" in third.headers
    finally:
        reset_rate_limits()
        app.dependency_overrides.clear()


def test_rate_limit_can_be_disabled(monkeypatch):
    def override_get_db():
        yield None

    app.dependency_overrides[get_db] = override_get_db
    monkeypatch.setattr(settings, "rate_limit_enabled", False)
    monkeypatch.setattr(settings, "rate_limit_requests_per_minute", 1)
    reset_rate_limits()

    try:
        client = TestClient(app)
        for _ in range(3):
            response = client.get("/api/v1/services")
            assert response.status_code == 401
    finally:
        reset_rate_limits()
        app.dependency_overrides.clear()


def test_timing_header_present_on_health():
    client = TestClient(app)
    response = client.get("/health")
    assert response.status_code == 200
    assert "X-Process-Time-Ms" in response.headers
    assert float(response.headers["X-Process-Time-Ms"]) >= 0.0


def test_health_response_time_under_threshold():
    client = TestClient(app)
    start = time.perf_counter()
    response = client.get("/health")
    elapsed_ms = (time.perf_counter() - start) * 1000.0
    assert response.status_code == 200
    assert elapsed_ms < 2000.0


def test_structured_404_error():
    client = TestClient(app)
    response = client.get("/api/v1/route-does-not-exist")
    assert response.status_code == 404
    body = response.json()
    assert body["code"] == "NOT_FOUND"
    assert "detail" in body


def test_structured_validation_error():
    def override_get_db():
        yield None

    app.dependency_overrides[get_db] = override_get_db
    try:
        client = TestClient(app)
        response = client.post("/api/v1/auth/login", json={})
        assert response.status_code == 422
        body = response.json()
        assert body["code"] == "VALIDATION_ERROR"
        assert isinstance(body["detail"], list)
    finally:
        app.dependency_overrides.clear()


def test_unhandled_error_returns_structured_500():
    def boom():
        raise RuntimeError("boom")

    app.add_api_route("/__test_error", boom, methods=["GET"], name="test_error")
    try:
        client = TestClient(app, raise_server_exceptions=False)
        response = client.get("/__test_error")
        assert response.status_code == 500
        body = response.json()
        assert body["code"] == "INTERNAL_ERROR"
    finally:
        app.router.routes = [
            route
            for route in app.router.routes
            if getattr(route, "path", None) != "/__test_error"
        ]
