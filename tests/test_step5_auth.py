"""Step 5 tests: JWT authentication and role-based access control."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

import jwt
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker

from app.core.config import settings
from app.core.security import (
    create_access_token,
    decode_access_token,
    hash_password,
    verify_password,
)
from app.db.models import Alert, Service, User
from app.db.session import Base, get_db
from app.main import app


@pytest.fixture
def db_session_factory(tmp_path):
    db_path = tmp_path / "test_step5.db"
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

    app.dependency_overrides[get_db] = override_get_db
    client = TestClient(app)
    yield client
    app.dependency_overrides.clear()


@pytest.fixture
def seeded_users(db_session_factory):
    with db_session_factory() as db:
        admin = User(
            username="admin",
            hashed_password=hash_password("admin-pass"),
            role="admin",
            is_active=True,
        )
        viewer = User(
            username="viewer",
            hashed_password=hash_password("viewer-pass"),
            role="viewer",
            is_active=True,
        )
        inactive = User(
            username="inactive",
            hashed_password=hash_password("inactive-pass"),
            role="viewer",
            is_active=False,
        )
        db.add_all([admin, viewer, inactive])
        db.commit()
    return {"admin": "admin-pass", "viewer": "viewer-pass", "inactive": "inactive-pass"}


def _login(client, username: str, password: str):
    return client.post(
        "/api/v1/auth/login",
        json={"username": username, "password": password},
    )


def _auth_headers(client, username: str, password: str) -> dict[str, str]:
    response = _login(client, username, password)
    assert response.status_code == 200, response.text
    token = response.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def test_password_hashing_round_trip():
    hashed = hash_password("secret")
    assert hashed != "secret"
    assert verify_password("secret", hashed) is True
    assert verify_password("wrong", hashed) is False


def test_jwt_create_decode_round_trip():
    token = create_access_token(subject="alice", role="admin")
    payload = decode_access_token(token)
    assert payload["sub"] == "alice"
    assert payload["role"] == "admin"
    assert "exp" in payload


def test_login_success(api_client, seeded_users):
    response = _login(api_client, "admin", "admin-pass")
    assert response.status_code == 200
    data = response.json()
    assert data["token_type"] == "bearer"
    assert data["access_token"]
    assert data["user"]["username"] == "admin"
    assert data["user"]["role"] == "admin"
    assert data["expires_in"] > 0


def test_login_wrong_password(api_client, seeded_users):
    response = _login(api_client, "admin", "wrong")
    assert response.status_code == 401


def test_login_unknown_user(api_client, seeded_users):
    response = _login(api_client, "nobody", "any")
    assert response.status_code == 401


def test_login_inactive_user(api_client, seeded_users):
    response = _login(api_client, "inactive", "inactive-pass")
    assert response.status_code == 401


def test_me_with_valid_token(api_client, seeded_users):
    headers = _auth_headers(api_client, "viewer", "viewer-pass")
    response = api_client.get("/api/v1/auth/me", headers=headers)
    assert response.status_code == 200
    body = response.json()
    assert body["username"] == "viewer"
    assert body["role"] == "viewer"


def test_me_without_token(api_client, seeded_users):
    response = api_client.get("/api/v1/auth/me")
    assert response.status_code == 401


def test_me_with_invalid_token(api_client, seeded_users):
    response = api_client.get(
        "/api/v1/auth/me",
        headers={"Authorization": "Bearer not-a-valid-token"},
    )
    assert response.status_code == 401


def test_me_with_expired_token(api_client, seeded_users):
    expired = jwt.encode(
        {
            "sub": "admin",
            "role": "admin",
            "exp": int(
                (datetime.now(timezone.utc) - timedelta(minutes=1)).timestamp()
            ),
        },
        settings.jwt_secret_key,
        algorithm=settings.jwt_algorithm,
    )
    response = api_client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {expired}"},
    )
    assert response.status_code == 401


def test_protected_endpoints_without_auth(api_client, seeded_users):
    for path in (
        "/api/v1/services",
        "/api/v1/alerts",
        "/api/v1/health/overall",
    ):
        response = api_client.get(path)
        assert response.status_code == 401, f"{path} should require auth"


def test_viewer_can_read_services(api_client, seeded_users):
    headers = _auth_headers(api_client, "viewer", "viewer-pass")
    response = api_client.get("/api/v1/services", headers=headers)
    assert response.status_code == 200


def test_viewer_cannot_create_service(api_client, seeded_users):
    headers = _auth_headers(api_client, "viewer", "viewer-pass")
    response = api_client.post(
        "/api/v1/services",
        json={"name": "svc", "base_url": "http://localhost:9999"},
        headers=headers,
    )
    assert response.status_code == 403


def test_admin_can_create_service(api_client, seeded_users):
    headers = _auth_headers(api_client, "admin", "admin-pass")
    response = api_client.post(
        "/api/v1/services",
        json={"name": "svc", "base_url": "http://localhost:9999"},
        headers=headers,
    )
    assert response.status_code == 201


def test_viewer_cannot_delete_service(api_client, seeded_users):
    headers_admin = _auth_headers(api_client, "admin", "admin-pass")
    created = api_client.post(
        "/api/v1/services",
        json={"name": "svc_del", "base_url": "http://localhost:9999"},
        headers=headers_admin,
    ).json()
    headers_viewer = _auth_headers(api_client, "viewer", "viewer-pass")
    response = api_client.delete(
        f"/api/v1/services/{created['id']}",
        headers=headers_viewer,
    )
    assert response.status_code == 403


def test_admin_can_delete_service(api_client, seeded_users):
    headers = _auth_headers(api_client, "admin", "admin-pass")
    created = api_client.post(
        "/api/v1/services",
        json={"name": "svc_del2", "base_url": "http://localhost:9999"},
        headers=headers,
    ).json()
    response = api_client.delete(
        f"/api/v1/services/{created['id']}",
        headers=headers,
    )
    assert response.status_code == 204


def test_viewer_can_close_alert_and_resolved_by_is_username(
    api_client, seeded_users, db_session_factory
):
    with db_session_factory() as db:
        service = Service(
            name="svc_alert", base_url="http://localhost:9999", enabled=True
        )
        db.add(service)
        db.commit()
        db.refresh(service)
        alert = Alert(
            service_id=service.id,
            created_at=datetime.now(timezone.utc),
            type="threshold",
            metric_name="error_rate",
            severity="high",
            message="test",
            observed_value=0.2,
            threshold_value=0.05,
            status="open",
        )
        db.add(alert)
        db.commit()
        db.refresh(alert)
        alert_id = alert.id

    headers = _auth_headers(api_client, "viewer", "viewer-pass")
    response = api_client.patch(
        f"/api/v1/alerts/{alert_id}",
        json={"status": "closed"},
        headers=headers,
    )
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "closed"
    assert body["resolved_by"] == "viewer"
    assert body["resolved_at"] is not None