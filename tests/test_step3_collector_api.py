"""Step 3 tests: collector persistence, simple alerting and minimal API."""
from __future__ import annotations

import asyncio
from datetime import datetime, timezone

import httpx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.db import models  # noqa: F401
from app.db.models import Alert, HealthCheck, MetricSample, Service
from app.db.session import Base, get_db
from app.main import app
from app.services.collector import collect_service_once
from app.api.deps import get_current_user
from app.db.models import Service, User  

@pytest.fixture
def db_session_factory(tmp_path):
    db_path = tmp_path / "test_step3.db"
    engine = create_engine(
        f"sqlite:///{db_path}",
        connect_args={"check_same_thread": False},
    )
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
            name="service_a",
            base_url="http://service-a.test",
            description="test service",
            enabled=True,
        )
        db.add(service)
        db.commit()
        db.refresh(service)
        return service


def metrics_payload(**overrides):
    payload = {
        "service": "service_a",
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
        "latency_avg_ms": 2.0,
        "latency_p95_ms": 3.0,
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


def test_collect_once_healthy_creates_health_and_metrics(db_session_factory):
    service = make_service(db_session_factory)

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/health":
            return httpx.Response(200, json={"status": "healthy"})
        if request.url.path == "/metrics":
            return httpx.Response(200, json=metrics_payload())
        return httpx.Response(404)

    run_collect(service, db_session_factory, handler)

    with db_session_factory() as db:
        assert db.query(HealthCheck).count() == 1
        assert db.query(MetricSample).count() == 1
        assert db.query(Alert).count() == 0
        sample = db.query(MetricSample).first()
        assert sample is not None
        assert sample.requests_total == 10
        assert sample.error_rate == 0.0


def test_collect_once_error_rate_creates_alert_and_dedupes(db_session_factory):
    service = make_service(db_session_factory)

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/health":
            return httpx.Response(200, json={"status": "healthy"})
        if request.url.path == "/metrics":
            return httpx.Response(
                200,
                json=metrics_payload(error_rate=0.25, errors_total=25, requests_total=100),
            )
        return httpx.Response(404)

    run_collect(service, db_session_factory, handler)
    run_collect(service, db_session_factory, handler)

    with db_session_factory() as db:
        alerts = db.query(Alert).all()
        assert len(alerts) == 1
        alert = alerts[0]
        assert alert.metric_name == "error_rate"
        assert alert.status == "open"
        assert alert.observed_value == 0.25
        assert alert.threshold_value == 0.05
        assert db.query(MetricSample).count() == 2


def test_collect_once_down_creates_availability_alert(db_session_factory):
    service = make_service(db_session_factory)

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            503,
            json={"detail": "Service is temporarily down", "error_code": "SERVICE_DOWN"},
        )

    run_collect(service, db_session_factory, handler)

    with db_session_factory() as db:
        assert db.query(HealthCheck).count() == 1
        assert db.query(MetricSample).count() == 0
        alerts = db.query(Alert).all()
        assert len(alerts) == 1
        assert alerts[0].metric_name == "availability"
        assert alerts[0].severity == "critical"
        assert alerts[0].status == "open"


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


def seed_step3_data(factory):
    with factory() as db:
        service = Service(
            name="service_a",
            base_url="http://localhost:8101",
            enabled=True,
        )
        db.add(service)
        db.commit()
        db.refresh(service)

        db.add(
            HealthCheck(
                service_id=service.id,
                timestamp=datetime.now(timezone.utc),
                status="healthy",
                http_status=200,
                latency_ms=1.5,
            )
        )
        db.add(
            MetricSample(
                service_id=service.id,
                timestamp=datetime.now(timezone.utc),
                requests_total=10,
                errors_total=0,
                error_rate=0.0,
                latency_avg_ms=2.0,
                latency_p95_ms=3.0,
                predictions_total=5,
                availability=1.0,
                status="healthy",
            )
        )
        alert = Alert(
            service_id=service.id,
            created_at=datetime.now(timezone.utc),
            type="threshold",
            metric_name="error_rate",
            severity="high",
            message="test alert",
            observed_value=0.2,
            threshold_value=0.05,
            status="open",
        )
        db.add(alert)
        db.commit()
        db.refresh(alert)
        return service.id, alert.id


def test_api_services_metrics_health_and_alerts(api_client, db_session_factory):
    service_id, alert_id = seed_step3_data(db_session_factory)

    services_resp = api_client.get("/api/v1/services")
    assert services_resp.status_code == 200
    services = services_resp.json()
    assert len(services) == 1
    assert services[0]["name"] == "service_a"
    assert services[0]["latest_status"] == "healthy"

    metrics_resp = api_client.get(f"/api/v1/services/{service_id}/metrics")
    assert metrics_resp.status_code == 200
    metrics = metrics_resp.json()
    assert len(metrics) == 1
    assert metrics[0]["predictions_total"] == 5

    missing_resp = api_client.get("/api/v1/services/9999/metrics")
    assert missing_resp.status_code == 404

    overall_resp = api_client.get("/api/v1/health/overall")
    assert overall_resp.status_code == 200
    overall = overall_resp.json()
    assert overall["total_services"] == 1
    assert overall["healthy_services"] == 1
    assert overall["open_alerts"] == 1
    assert overall["overall_status"] == "degraded"

    alerts_resp = api_client.get("/api/v1/alerts?status=open")
    assert alerts_resp.status_code == 200
    alerts = alerts_resp.json()
    assert len(alerts) == 1
    assert alerts[0]["id"] == alert_id
    assert alerts[0]["status"] == "open"


def test_api_patch_alert_closes_it(api_client, db_session_factory):
    _, alert_id = seed_step3_data(db_session_factory)

    patch_resp = api_client.patch(
        f"/api/v1/alerts/{alert_id}",
        json={"status": "closed"},
    )
    assert patch_resp.status_code == 200
    payload = patch_resp.json()
    assert payload["status"] == "closed"
    assert payload["resolved_at"] is not None
    assert payload["resolved_by"] == "test_admin"

    open_resp = api_client.get("/api/v1/alerts?status=open")
    assert open_resp.status_code == 200
    assert open_resp.json() == []

    missing_resp = api_client.patch(
        "/api/v1/alerts/9999",
        json={"status": "closed"},
    )
    assert missing_resp.status_code == 404