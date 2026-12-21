"""Tests for simulated AI service B."""
from __future__ import annotations

import time

import pytest
from fastapi.testclient import TestClient

from simulated_services.service_b.main import app, faults, metrics


@pytest.fixture(autouse=True)
def reset_service_b_state():
    faults.reset()
    metrics.reset()
    yield
    faults.reset()
    metrics.reset()


@pytest.fixture
def client() -> TestClient:
    return TestClient(app)


def test_health_returns_healthy(client):
    response = client.get("/health")
    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "healthy"
    assert payload["service"] == "service_b"


def test_metrics_structure(client):
    response = client.get("/metrics")
    assert response.status_code == 200
    payload = response.json()
    for key in (
        "service",
        "version",
        "timestamp",
        "uptime_seconds",
        "status",
        "availability",
        "requests_total",
        "errors_total",
        "error_rate",
        "predict_requests_total",
        "predict_errors_total",
        "predictions_total",
        "latency_avg_ms",
        "latency_p95_ms",
        "fault_mode",
    ):
        assert key in payload


def test_predict_valid_text_returns_label_and_confidence(client):
    response = client.post(
        "/predict",
        json={"text": "Gagnez un smartphone gratuitement en cliquant ici"},
    )
    assert response.status_code == 200
    payload = response.json()
    assert payload["label"] in ("spam", "ham")
    assert 0.0 <= payload["confidence"] <= 1.0
    assert payload["model_name"] == "tfidf-logistic-regression"
    assert "disclaimer" in payload


def test_predict_counts_prediction(client):
    client.post("/predict", json={"text": "Bonjour, pouvez-vous confirmer la reunion ?"})
    payload = client.get("/metrics").json()
    assert payload["predictions_total"] == 1
    assert payload["predict_requests_total"] == 1
    assert payload["requests_total"] == 1


@pytest.mark.parametrize(
    "payload",
    [
        {"text": ""},
        {},
        {"text": 123},
    ],
)
def test_predict_invalid_input_returns_422(client, payload):
    response = client.post("/predict", json=payload)
    assert response.status_code == 422


def test_fault_error_injection_and_reset(client):
    set_response = client.post("/_admin/fault", json={"error_rate": 1.0})
    assert set_response.status_code == 200
    assert set_response.json()["error_rate"] == 1.0

    error_response = client.post("/predict", json={"text": "test message"})
    assert error_response.status_code == 500
    assert error_response.json()["error_code"] == "INJECTED_ERROR"

    metrics_payload = client.get("/metrics").json()
    assert metrics_payload["errors_total"] == 1
    assert metrics_payload["predict_errors_total"] == 1
    assert metrics_payload["predictions_total"] == 0

    reset_response = client.post("/_admin/fault/reset")
    assert reset_response.status_code == 200
    assert reset_response.json()["error_rate"] == 0.0

    ok_response = client.post("/predict", json={"text": "Merci pour votre commande"})
    assert ok_response.status_code == 200


def test_fault_down_mode_returns_503_and_reset(client):
    client.post("/_admin/fault", json={"down": True})

    health_response = client.get("/health")
    assert health_response.status_code == 503
    assert health_response.json()["status"] == "unhealthy"

    predict_response = client.post("/predict", json={"text": "test message"})
    assert predict_response.status_code == 503
    assert predict_response.json()["error_code"] == "SERVICE_DOWN"

    metrics_response = client.get("/metrics")
    assert metrics_response.status_code == 503

    client.post("/_admin/fault/reset")
    assert client.get("/health").status_code == 200
    assert client.post("/predict", json={"text": "test message"}).status_code == 200


def test_fault_latency_injection(client):
    client.post("/_admin/fault", json={"latency_ms": 50})
    start = time.perf_counter()
    response = client.get("/health")
    elapsed = time.perf_counter() - start
    assert response.status_code == 200
    assert elapsed >= 0.04


def test_metrics_reset(client):
    client.post("/predict", json={"text": "test message"})
    assert client.get("/metrics").json()["predictions_total"] == 1

    reset_response = client.post("/_admin/metrics/reset")
    assert reset_response.status_code == 200

    payload = client.get("/metrics").json()
    assert payload["requests_total"] == 0
    assert payload["predictions_total"] == 0
    assert payload["errors_total"] == 0
