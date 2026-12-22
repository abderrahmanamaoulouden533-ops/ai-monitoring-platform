"""Step 6 tests: complete alert engine (multi-threshold, auto-resolution, transitions, filters, audit)."""
from __future__ import annotations

import asyncio
from datetime import datetime, timedelta, timezone

import httpx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker

from app.api.deps import get_current_user
from app.db import models  # noqa: F401
from app.db.models import Alert, AuditLog, HealthCheck, MetricSample, Service, User
from app.db.session import Base, get_db
from app.main import app
from app.services.collector import collect_service_once


@pytest.fixture
def db_session_factory(tmp_path):
    db_path = tmp_path / "test_step6.db"
    engine = create_engine(
        f"sqlite:///{db_path}",
        connect_args={"check_same_thread": False},
    )

    @event.listens_for(engine, "connect")
    def _fk_pragma(dbapi_connection, connection_record):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    Base.metadata.create_all(bind=engine)
    factory = sessionmaker(
        bind=engine,
        autoflush=False,
        autocommit=False,
        expire_on_commit=False,
    )
    yield factory
    Base.metadata.drop_all(bind=engine)
    engine.dispose()


def make_service(factory) -> Service:
    with factory() as db:
        service = Service(
            name="service_step6",
            base_url="http://service-step6.test",
            enabled=True,
        )
        db.add(service)
        db.commit()
        db.refresh(service)
        return service


def metrics_payload(**overrides):
    payload = {
        "service": "service_step6",
        "version": "1.0.0",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "uptime_seconds": 10.0,
        "status": "healthy",
        "availability": 1.0,
        "requests_total": 10,
        "errors_total": 0,
        "error_rate": 0.0,
        "predict_requests_total": 5,
        "predict_errors_total": 0,
        "predictions_total": 5,
        "latency_avg_ms": 1.0,
        "latency_p95_ms": 2.0,
        "fault_mode": {"latency_ms": 0.0, "error_rate": 0.0, "down": False},
    }
    payload.update(overrides)
    return payload


def run_collect(service, factory, handler):
    async def _inner():
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
            with factory() as db:
                await collect_service_once(service, db, client, timeout=1.0)

    asyncio.run(_inner())


def test_collector_evaluates_all_thresholds_and_auto_resolves(db_session_factory):
    service = make_service(db_session_factory)
    state = {
        "health_status": "healthy",
        "health_code": 200,
        "error_rate": 0.0,
        "latency_avg_ms": 1.0,
        "latency_p95_ms": 2.0,
    }

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/health":
            return httpx.Response(
                state["health_code"],
                json={
                    "status": state["health_status"],
                    "service": "service_step6",
                    "version": "1.0.0",
                },
            )
        if request.url.path == "/metrics":
            return httpx.Response(
                200,
                json=metrics_payload(
                    error_rate=state["error_rate"],
                    latency_avg_ms=state["latency_avg_ms"],
                    latency_p95_ms=state["latency_p95_ms"],
                    status=state["health_status"],
                    availability=1.0 if state["health_status"] == "healthy" else 0.0,
                ),
            )
        return httpx.Response(404)

    run_collect(service, db_session_factory, handler)
    with db_session_factory() as db:
        assert db.query(Alert).count() == 0

    state["error_rate"] = 0.2
    run_collect(service, db_session_factory, handler)
    with db_session_factory() as db:
        alerts = db.query(Alert).all()
        assert len(alerts) == 1
        assert alerts[0].metric_name == "error_rate"
        assert alerts[0].status == "open"

    state["error_rate"] = 0.0
    run_collect(service, db_session_factory, handler)
    with db_session_factory() as db:
        alert = db.query(Alert).filter(Alert.metric_name == "error_rate").first()
        assert alert.status == "closed"
        assert alert.resolved_by == "system"

    state["latency_avg_ms"] = 30.0
    state["latency_p95_ms"] = 60.0
    run_collect(service, db_session_factory, handler)
    with db_session_factory() as db:
        open_names = {
            a.metric_name
            for a in db.query(Alert).filter(Alert.status == "open").all()
        }
        assert "latency_avg_ms" in open_names
        assert "latency_p95_ms" in open_names

    state["latency_avg_ms"] = 1.0
    state["latency_p95_ms"] = 2.0
    run_collect(service, db_session_factory, handler)
    with db_session_factory() as db:
        for name in ("latency_avg_ms", "latency_p95_ms"):
            alert = (
                db.query(Alert)
                .filter(Alert.metric_name == name)
                .order_by(Alert.id.desc())
                .first()
            )
            assert alert.status == "closed"
            assert alert.resolved_by == "system"


def test_collector_availability_auto_resolves(db_session_factory):
    service = make_service(db_session_factory)
    state = {"down": True}

    def handler(request: httpx.Request) -> httpx.Response:
        if state["down"]:
            return httpx.Response(
                503,
                json={"detail": "Service is temporarily down", "error_code": "SERVICE_DOWN"},
            )
        if request.url.path == "/health":
            return httpx.Response(
                200,
                json={"status": "healthy", "service": "service_step6", "version": "1.0.0"},
            )
        if request.url.path == "/metrics":
            return httpx.Response(200, json=metrics_payload())
        return httpx.Response(404)

    run_collect(service, db_session_factory, handler)
    with db_session_factory() as db:
        alert = db.query(Alert).filter(Alert.metric_name == "availability").first()
        assert alert is not None
        assert alert.status == "open"
        assert alert.severity == "critical"

    state["down"] = False
    run_collect(service, db_session_factory, handler)
    with db_session_factory() as db:
        alert = (
            db.query(Alert)
            .filter(Alert.metric_name == "availability")
            .order_by(Alert.id.desc())
            .first()
        )
        assert alert.status == "closed"
        assert alert.resolved_by == "system"


@pytest.fixture
def api_client(db_session_factory):
    def override_get_db():
        db = db_session_factory()
        try:
            yield db
        finally:
            db.close()

    def override_get_current_user():
        return User(
            id=1,
            username="test_admin",
            hashed_password="x",
            role="admin",
            is_active=True,
            created_at=datetime.now(timezone.utc),
        )

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_current_user] = override_get_current_user
    client = TestClient(app)
    yield client
    app.dependency_overrides.clear()


def seed_alert(factory, *, service_name: str = "svc", status: str = "open", severity: str = "high", metric_name: str = "error_rate", created_at: datetime | None = None) -> tuple[int, int]:
    with factory() as db:
        service = Service(name=service_name, base_url="http://localhost:9999", enabled=True)
        db.add(service)
        db.commit()
        db.refresh(service)
        alert = Alert(
            service_id=service.id,
            created_at=created_at or datetime.now(timezone.utc),
            type="threshold",
            metric_name=metric_name,
            severity=severity,
            message="test alert",
            observed_value=0.2,
            threshold_value=0.05,
            status=status,
        )
        db.add(alert)
        db.commit()
        db.refresh(alert)
        return service.id, alert.id


def test_alert_lifecycle_transitions(api_client, db_session_factory):
    _, alert_id = seed_alert(db_session_factory, status="open")

    ack = api_client.patch(f"/api/v1/alerts/{alert_id}", json={"status": "acknowledged"})
    assert ack.status_code == 200
    assert ack.json()["status"] == "acknowledged"

    closed = api_client.patch(f"/api/v1/alerts/{alert_id}", json={"status": "closed"})
    assert closed.status_code == 200
    body = closed.json()
    assert body["status"] == "closed"
    assert body["resolved_by"] == "test_admin"
    assert body["resolved_at"] is not None

    invalid = api_client.patch(f"/api/v1/alerts/{alert_id}", json={"status": "acknowledged"})
    assert invalid.status_code == 409

    reopened = api_client.patch(f"/api/v1/alerts/{alert_id}", json={"status": "open"})
    assert reopened.status_code == 200
    assert reopened.json()["resolved_at"] is None

    ignored = api_client.patch(f"/api/v1/alerts/{alert_id}", json={"status": "ignored"})
    assert ignored.status_code == 200
    assert ignored.json()["status"] == "ignored"

    closed_from_ignored = api_client.patch(
        f"/api/v1/alerts/{alert_id}", json={"status": "closed"}
    )
    assert closed_from_ignored.status_code == 200


def test_alert_filters(api_client, db_session_factory):
    old_time = datetime.now(timezone.utc) - timedelta(days=2)
    svc1_id, _ = seed_alert(
        db_session_factory,
        service_name="svc1",
        status="open",
        severity="high",
        metric_name="error_rate",
        created_at=old_time,
    )
    svc2_id, _ = seed_alert(
        db_session_factory,
        service_name="svc2",
        status="closed",
        severity="critical",
        metric_name="availability",
    )
    seed_alert(
        db_session_factory,
        service_name="svc3",
        status="acknowledged",
        severity="warning",
        metric_name="latency_avg_ms",
    )

    resp = api_client.get("/api/v1/alerts", params={"status": "open"})
    assert resp.status_code == 200
    assert len(resp.json()) == 1
    assert resp.json()[0]["status"] == "open"

    resp = api_client.get("/api/v1/alerts", params={"service_id": svc2_id})
    assert resp.status_code == 200
    assert len(resp.json()) == 1
    assert resp.json()[0]["metric_name"] == "availability"

    resp = api_client.get("/api/v1/alerts", params={"severity": "warning"})
    assert resp.status_code == 200
    assert len(resp.json()) == 1

    resp = api_client.get("/api/v1/alerts", params={"metric_name": "latency_avg_ms"})
    assert resp.status_code == 200
    assert len(resp.json()) == 1

    since = (datetime.now(timezone.utc) - timedelta(hours=1)).isoformat()
    resp = api_client.get("/api/v1/alerts", params={"since": since})
    assert resp.status_code == 200
    assert len(resp.json()) == 2


def test_audit_logs_created_and_admin_only(api_client, db_session_factory):
    _, alert_id = seed_alert(db_session_factory, status="open")
    api_client.patch(f"/api/v1/alerts/{alert_id}", json={"status": "closed"})

    with db_session_factory() as db:
        logs = db.query(AuditLog).all()
        assert any(log.action == "alert.closed" and log.username == "test_admin" for log in logs)

    resp = api_client.get("/api/v1/audit-logs")
    assert resp.status_code == 200
    payload = resp.json()
    assert any(item["action"] == "alert.closed" for item in payload)

    def viewer_user():
        return User(
            id=2,
            username="test_viewer",
            hashed_password="x",
            role="viewer",
            is_active=True,
            created_at=datetime.now(timezone.utc),
        )

    app.dependency_overrides[get_current_user] = viewer_user
    resp = api_client.get("/api/v1/audit-logs")
    assert resp.status_code == 403
