"""Step 4 tests: full service registry CRUD and cascade deletion."""
from __future__ import annotations

from datetime import datetime, timezone

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker

from app.db.models import Alert, HealthCheck, MetricSample, Service  # noqa: F401
from app.db.session import Base, get_db
from app.main import app
from app.api.deps import get_current_user
from app.db.models import Service, User  

@pytest.fixture
def db_session_factory(tmp_path):
    db_path = tmp_path / "test_step4.db"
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


def test_create_service_returns_201(api_client):
    payload = {
        "name": "service_b",
        "base_url": "http://localhost:8102/",
        "description": "Text classifier",
        "service_type": "ai",
        "enabled": True,
    }
    response = api_client.post("/api/v1/services", json=payload)
    assert response.status_code == 201
    body = response.json()
    assert body["id"] > 0
    assert body["name"] == "service_b"
    assert body["base_url"] == "http://localhost:8102"
    assert body["enabled"] is True
    assert body["latest_status"] is None


def test_create_duplicate_name_returns_409(api_client):
    payload = {
        "name": "service_dup",
        "base_url": "http://localhost:8103",
    }
    first = api_client.post("/api/v1/services", json=payload)
    assert first.status_code == 201

    second = api_client.post("/api/v1/services", json=payload)
    assert second.status_code == 409
    assert "already exists" in second.json()["detail"]


@pytest.mark.parametrize(
    "payload",
    [
        {"name": "", "base_url": "http://localhost:8103"},
        {"name": "ok", "base_url": "not-a-url"},
        {"name": "ok"},
    ],
)
def test_create_invalid_payload_returns_422(api_client, payload):
    response = api_client.post("/api/v1/services", json=payload)
    assert response.status_code == 422


def test_list_and_get_service_and_404(api_client):
    created = api_client.post(
        "/api/v1/services",
        json={"name": "svc_list", "base_url": "http://localhost:8110"},
    ).json()

    list_response = api_client.get("/api/v1/services")
    assert list_response.status_code == 200
    names = [item["name"] for item in list_response.json()]
    assert "svc_list" in names

    get_response = api_client.get(f"/api/v1/services/{created['id']}")
    assert get_response.status_code == 200
    assert get_response.json()["name"] == "svc_list"

    missing_response = api_client.get("/api/v1/services/999999")
    assert missing_response.status_code == 404


def test_patch_service_and_404_and_duplicate_conflict(api_client):
    svc1 = api_client.post(
        "/api/v1/services",
        json={"name": "svc_one", "base_url": "http://localhost:8111"},
    ).json()
    api_client.post(
        "/api/v1/services",
        json={"name": "svc_two", "base_url": "http://localhost:8112"},
    )

    patch_response = api_client.patch(
        f"/api/v1/services/{svc1['id']}",
        json={"enabled": False, "description": "updated"},
    )
    assert patch_response.status_code == 200
    updated = patch_response.json()
    assert updated["enabled"] is False
    assert updated["description"] == "updated"
    assert updated["name"] == "svc_one"

    conflict = api_client.patch(
        f"/api/v1/services/{svc1['id']}",
        json={"name": "svc_two"},
    )
    assert conflict.status_code == 409

    missing = api_client.patch(
        "/api/v1/services/999999",
        json={"enabled": True},
    )
    assert missing.status_code == 404


def test_delete_service_cascades_and_returns_404(api_client, db_session_factory):
    created = api_client.post(
        "/api/v1/services",
        json={"name": "svc_delete", "base_url": "http://localhost:8120"},
    ).json()
    service_id = created["id"]

    with db_session_factory() as db:
        db.add(
            HealthCheck(
                service_id=service_id,
                timestamp=datetime.now(timezone.utc),
                status="healthy",
                http_status=200,
                latency_ms=1.0,
            )
        )
        db.add(
            MetricSample(
                service_id=service_id,
                timestamp=datetime.now(timezone.utc),
                requests_total=5,
                errors_total=0,
                error_rate=0.0,
                latency_avg_ms=1.0,
                latency_p95_ms=2.0,
                predictions_total=2,
                availability=1.0,
                status="healthy",
            )
        )
        db.add(
            Alert(
                service_id=service_id,
                created_at=datetime.now(timezone.utc),
                type="threshold",
                metric_name="error_rate",
                severity="high",
                message="test",
                observed_value=0.2,
                threshold_value=0.05,
                status="open",
            )
        )
        db.commit()

    delete_response = api_client.delete(f"/api/v1/services/{service_id}")
    assert delete_response.status_code == 204

    with db_session_factory() as db:
        assert db.query(Service).filter(Service.id == service_id).first() is None
        assert db.query(HealthCheck).filter(HealthCheck.service_id == service_id).count() == 0
        assert db.query(MetricSample).filter(MetricSample.service_id == service_id).count() == 0
        assert db.query(Alert).filter(Alert.service_id == service_id).count() == 0

    second_delete = api_client.delete(f"/api/v1/services/{service_id}")
    assert second_delete.status_code == 404
