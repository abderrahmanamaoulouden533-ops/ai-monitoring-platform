"""Periodic collector for health checks and metrics (step 3)."""
from __future__ import annotations

import asyncio
import logging
import time
from datetime import datetime, timezone

import httpx
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import settings
from app.db.models import HealthCheck, MetricSample, Service
from app.db.session import SessionLocal
from app.services.alerts import (
    create_availability_alert,
    evaluate_error_rate_alert,
)

logger = logging.getLogger(__name__)


def _base_url(service: Service) -> str:
    return service.base_url.rstrip("/")


async def collect_service_once(
    service: Service,
    db: Session,
    client: httpx.AsyncClient,
    timeout: float,
) -> None:
    base = _base_url(service)

    health_status = "unhealthy"
    http_status: int | None = None
    latency_ms: float | None = None
    error_message: str | None = None

    start = time.perf_counter()
    try:
        response = await client.get(f"{base}/health", timeout=timeout)
        latency_ms = round((time.perf_counter() - start) * 1000.0, 2)
        http_status = response.status_code
        if response.status_code == 200:
            payload = response.json()
            if payload.get("status") == "healthy":
                health_status = "healthy"
            else:
                error_message = f"Health payload status={payload.get('status')}"
        else:
            error_message = f"HTTP {response.status_code}"
    except (httpx.HTTPError, ValueError) as exc:
        latency_ms = round((time.perf_counter() - start) * 1000.0, 2)
        error_message = str(exc)

    db.add(
        HealthCheck(
            service_id=service.id,
            timestamp=datetime.now(timezone.utc),
            status=health_status,
            http_status=http_status,
            latency_ms=latency_ms,
            error_message=error_message,
        )
    )
    db.commit()

    if health_status != "healthy":
        create_availability_alert(
            db,
            service_id=service.id,
            service_name=service.name,
            reason=error_message or "health check failed",
        )

    try:
        response = await client.get(f"{base}/metrics", timeout=timeout)
        if response.status_code != 200:
            return
        data = response.json()
    except (httpx.HTTPError, ValueError) as exc:
        logger.warning("Metrics collection failed for %s: %s", service.name, exc)
        return

    sample = MetricSample(
        service_id=service.id,
        timestamp=datetime.now(timezone.utc),
        requests_total=int(data.get("requests_total", 0)),
        errors_total=int(data.get("errors_total", 0)),
        error_rate=float(data.get("error_rate", 0.0)),
        latency_avg_ms=float(data.get("latency_avg_ms", 0.0)),
        latency_p95_ms=float(data.get("latency_p95_ms", 0.0)),
        predictions_total=int(data.get("predictions_total", 0)),
        availability=float(data.get("availability", 1.0)),
        status=str(data.get("status", "unknown")),
    )
    db.add(sample)
    db.commit()

    if sample.status == "down" or sample.availability < 1.0:
        create_availability_alert(
            db,
            service_id=service.id,
            service_name=service.name,
            reason=f"metrics status={sample.status}, availability={sample.availability}",
        )

    evaluate_error_rate_alert(
        db,
        service_id=service.id,
        service_name=service.name,
        error_rate=sample.error_rate,
        threshold=settings.alert_error_rate_threshold,
    )


async def run_collection_cycle(
    session_factory: sessionmaker = SessionLocal,
) -> None:
    with session_factory() as db:
        services = (
            db.query(Service)
            .filter(Service.enabled.is_(True))
            .order_by(Service.id)
            .all()
        )
        if not services:
            return

        async with httpx.AsyncClient() as client:
            for service in services:
                await collect_service_once(
                    service,
                    db,
                    client,
                    settings.collector_timeout_seconds,
                )


async def collector_loop() -> None:
    logger.info(
        "Collector loop started (interval=%ss, timeout=%ss)",
        settings.collector_interval_seconds,
        settings.collector_timeout_seconds,
    )
    while True:
        try:
            await run_collection_cycle()
        except Exception:
            logger.exception("Collector cycle failed")
        await asyncio.sleep(settings.collector_interval_seconds)