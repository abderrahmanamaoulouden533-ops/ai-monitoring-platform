"""Step 7 tests: data-driven anomaly detection (z-score + relative dev + Isolation Forest)."""
from __future__ import annotations

import asyncio
from datetime import datetime, timezone

import httpx
import pytest
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker

from app.db import models  # noqa: F401
from app.db.models import Alert, MetricSample, Service
from app.db.session import Base
from app.services.anomaly import (
    MIN_BASELINE,
    REL_DEV_HIGH,
    REL_DEV_WARN,
    Z_SCORE_HIGH,
    Z_SCORE_WARN,
    detect_anomaly,
    evaluate_service_anomalies,
)
from app.services.collector import collect_service_once


@pytest.fixture
def db_session_factory(tmp_path):
    db_path = tmp_path / "test_step7.db"
    engine = create_engine(
        f"sqlite:///{db_path}", connect_args={"check_same_thread": False}
    )

    @event.listens_for(engine, "connect")
    def _fk_pragma(dbapi_connection, connection_record):
        cur = dbapi_connection.cursor()
        cur.execute("PRAGMA foreign_keys=ON")
        cur.close()

    Base.metadata.create_all(bind=engine)
    factory = sessionmaker(
        bind=engine, autoflush=False, autocommit=False, expire_on_commit=False
    )
    yield factory
    Base.metadata.drop_all(bind=engine)
    engine.dispose()


def make_service(factory, name: str = "svc_anomaly") -> Service:
    with factory() as db:
        s = Service(name=name, base_url="http://svc-anomaly.test", enabled=True)
        db.add(s)
        db.commit()
        db.refresh(s)
        return s


def make_sample(service_id: int, **overrides) -> MetricSample:
    defaults = dict(
        service_id=service_id,
        status="healthy",
        availability=1.0,
        error_rate=0.0,
        latency_avg_ms=1.0,
        latency_p95_ms=2.0,
    )
    defaults.update(overrides)
    return MetricSample(**defaults)


def metrics_payload(**overrides):
    payload = {
        "service": "svc_anomaly",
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


# --- Unit tests (pure, no DB) -----------------------------------------------

def test_detect_anomaly_insufficient_baseline():
    """Moins de MIN_BASELINE points -> aucune anomalie (pas de faux positif)."""
    assert detect_anomaly("latency_avg_ms", 100.0, [1.0] * (MIN_BASELINE - 1)) is None


def test_detect_anomaly_normal_value():
    history = [1.0] * 20
    assert detect_anomaly("latency_avg_ms", 1.05, history) is None


def test_detect_anomaly_z_score_high():
    """Baseline variée + valeur aberrante -> z-score élevé, severity high."""
    history = [1.0, 1.02] * 10  # mean=1.01, std=0.01
    result = detect_anomaly("latency_avg_ms", 10.0, history)
    assert result is not None
    assert result["severity"] == "high"
    assert result["z_score"] > Z_SCORE_HIGH
    assert "ecarts-types" in result["explanation"]
    assert result["baseline_mean"] == pytest.approx(1.01)


def test_detect_anomaly_z_score_warning():
    """z-score entre WARN et HIGH -> severity warning."""
    history = [1.0, 1.02] * 10  # mean=1.01, std=0.01
    result = detect_anomaly("latency_avg_ms", 1.05, history)
    assert result is not None
    assert result["severity"] == "warning"
    assert Z_SCORE_WARN <= result["z_score"] < Z_SCORE_HIGH


def test_detect_anomaly_constant_baseline_deviation():
    """Baseline constante (std == 0) + valeur aberrante -> route 1b (déviation relative)."""
    history = [1.0] * 20
    result = detect_anomaly("latency_avg_ms", 10.0, history)
    assert result is not None
    assert result["severity"] == "high"  # +900% >= 100%
    assert result["anomaly_score"] >= REL_DEV_HIGH
    assert "baseline constante" in result["explanation"]
    assert "au-dessus" in result["explanation"]


def test_detect_anomaly_downtrend():
    """Une chute brutale est aussi une anomalie."""
    history = [10.0] * 20
    result = detect_anomaly("latency_avg_ms", 1.0, history)
    assert result is not None
    assert "en-dessous" in result["explanation"]
    assert result["anomaly_score"] == pytest.approx(0.9)


# --- Integration tests (DB + service) ---------------------------------------

def test_evaluate_service_anomalies_creates_alert(db_session_factory):
    service = make_service(db_session_factory)
    with db_session_factory() as db:
        for _ in range(10):
            db.add(make_sample(service.id, latency_avg_ms=1.0))
        db.commit()

        sample = make_sample(service.id, latency_avg_ms=10.0)
        db.add(sample)
        db.commit()
        db.refresh(sample)

        evaluate_service_anomalies(
            db, service_id=service.id, service_name=service.name, sample=sample
        )

    with db_session_factory() as db:
        alerts = db.query(Alert).filter(Alert.type == "anomaly").all()
        assert len(alerts) >= 1
        latency_alerts = [a for a in alerts if a.metric_name == "latency_avg_ms"]
        assert len(latency_alerts) == 1
        a = latency_alerts[0]
        assert a.severity in ("warning", "high")
        assert "baseline" in a.message
        assert a.observed_value == pytest.approx(10.0)
        assert a.threshold_value == pytest.approx(1.0)
        assert a.status == "open"


def test_anomaly_alert_auto_closes_when_back_to_normal(db_session_factory):
    service = make_service(db_session_factory)
    with db_session_factory() as db:
        for _ in range(10):
            db.add(make_sample(service.id, latency_avg_ms=1.0))
        db.commit()

        # Anomalie
        s1 = make_sample(service.id, latency_avg_ms=10.0)
        db.add(s1)
        db.commit()
        db.refresh(s1)
        evaluate_service_anomalies(
            db, service_id=service.id, service_name=service.name, sample=s1
        )

        # Retour à la normale (baseline = 10×1.0 + 1×10.0 -> variance réelle)
        s2 = make_sample(service.id, latency_avg_ms=1.0)
        db.add(s2)
        db.commit()
        db.refresh(s2)
        evaluate_service_anomalies(
            db, service_id=service.id, service_name=service.name, sample=s2
        )

    with db_session_factory() as db:
        alert = (
            db.query(Alert)
            .filter(Alert.type == "anomaly", Alert.metric_name == "latency_avg_ms")
            .order_by(Alert.id.desc())
            .first()
        )
        assert alert is not None
        assert alert.status == "closed"
        assert alert.resolved_by == "system"


def test_anomaly_skips_when_service_down(db_session_factory):
    service = make_service(db_session_factory)
    with db_session_factory() as db:
        for _ in range(10):
            db.add(make_sample(service.id, latency_avg_ms=1.0))
        db.commit()

        sample = make_sample(
            service.id, status="down", availability=0.0, latency_avg_ms=999.0
        )
        db.add(sample)
        db.commit()
        db.refresh(sample)

        evaluate_service_anomalies(
            db, service_id=service.id, service_name=service.name, sample=sample
        )

    with db_session_factory() as db:
        assert db.query(Alert).filter(Alert.type == "anomaly").count() == 0


# --- End-to-end via collector ----------------------------------------------

def test_collector_creates_anomaly_alert_after_history(db_session_factory):
    service = make_service(db_session_factory)

    def make_handler(latency_value: float):
        def handler(request: httpx.Request) -> httpx.Response:
            if request.url.path == "/health":
                return httpx.Response(
                    200,
                    json={"status": "healthy", "service": "svc_anomaly", "version": "1.0.0"},
                )
            if request.url.path == "/metrics":
                return httpx.Response(
                    200, json=metrics_payload(latency_avg_ms=latency_value)
                )
            return httpx.Response(404)
        return handler

    async def run_once(handler):
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
            with db_session_factory() as db:
                await collect_service_once(service, db, client, timeout=1.0)

    for _ in range(8):
        asyncio.run(run_once(make_handler(1.0)))

    asyncio.run(run_once(make_handler(50.0)))

    with db_session_factory() as db:
        anomalies = db.query(Alert).filter(Alert.type == "anomaly").all()
        assert len(anomalies) >= 1
        assert any(a.metric_name == "latency_avg_ms" for a in anomalies)
        assert any("baseline" in a.message for a in anomalies)