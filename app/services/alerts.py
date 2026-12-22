"""Threshold alerting with deduplication, lifecycle and auto-resolution."""
from __future__ import annotations

import logging
from datetime import datetime, timezone

from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.models import Alert, MetricSample
from app.services.audit import log_audit

logger = logging.getLogger(__name__)

ACTIVE_STATUSES = ("open", "acknowledged", "ignored")


def create_or_update_open_alert(
    db: Session,
    *,
    service_id: int,
    alert_type: str,
    metric_name: str,
    severity: str,
    message: str,
    observed_value: float | None,
    threshold_value: float | None,
) -> Alert:
    existing = (
        db.query(Alert)
        .filter(
            Alert.service_id == service_id,
            Alert.metric_name == metric_name,
            Alert.type == alert_type,
            Alert.status.in_(ACTIVE_STATUSES),
        )
        .order_by(Alert.id.desc())
        .first()
    )
    if existing is not None:
        existing.type = alert_type
        existing.severity = severity
        existing.message = message
        existing.observed_value = observed_value
        existing.threshold_value = threshold_value
        db.commit()
        db.refresh(existing)
        return existing

    alert = Alert(
        service_id=service_id,
        type=alert_type,
        metric_name=metric_name,
        severity=severity,
        message=message,
        observed_value=observed_value,
        threshold_value=threshold_value,
        status="open",
    )
    db.add(alert)
    db.commit()
    db.refresh(alert)
    return alert


def auto_close_resolved_alert(
    db: Session,
    *,
    service_id: int,
    metric_name: str,
    reason: str,
    alert_type: str | None = None,
) -> Alert | None:
    query = db.query(Alert).filter(
        Alert.service_id == service_id,
        Alert.metric_name == metric_name,
        Alert.status.in_(ACTIVE_STATUSES),
    )
    if alert_type is not None:
        query = query.filter(Alert.type == alert_type)
    existing = query.order_by(Alert.id.desc()).first()
    if existing is None:
        return None

    existing.status = "closed"
    existing.resolved_at = datetime.now(timezone.utc)
    existing.resolved_by = "system"
    db.commit()
    db.refresh(existing)

    log_audit(
        db,
        username="system",
        action="alert.auto_close",
        entity="alert",
        entity_id=existing.id,
        details={"metric_name": metric_name, "reason": reason},
    )
    return existing


def evaluate_threshold_metric(
    db: Session,
    *,
    service_id: int,
    service_name: str,
    metric_name: str,
    observed_value: float,
    threshold: float,
    severity: str,
    label: str,
) -> Alert | None:
    if observed_value > threshold:
        message = (
            f"{label} eleve pour {service_name}: "
            f"{observed_value:.4f} > seuil {threshold:.4f}"
        )
        return create_or_update_open_alert(
            db,
            service_id=service_id,
            alert_type="threshold",
            metric_name=metric_name,
            severity=severity,
            message=message,
            observed_value=observed_value,
            threshold_value=threshold,
        )
    return auto_close_resolved_alert(
        db,
        service_id=service_id,
        metric_name=metric_name,
        alert_type="threshold",
        reason=f"{metric_name} is back under threshold ({observed_value:.4f} <= {threshold:.4f})",
    )


def create_availability_alert(
    db: Session,
    *,
    service_id: int,
    service_name: str,
    reason: str,
) -> Alert:
    return create_or_update_open_alert(
        db,
        service_id=service_id,
        alert_type="threshold",
        metric_name="availability",
        severity="critical",
        message=f"Service indisponible: {service_name} ({reason})",
        observed_value=0.0,
        threshold_value=1.0,
    )


def resolve_availability_alert(
    db: Session,
    *,
    service_id: int,
    service_name: str,
) -> Alert | None:
    return auto_close_resolved_alert(
        db,
        service_id=service_id,
        metric_name="availability",
        alert_type="threshold",
        reason=f"{service_name} is healthy again",
    )


def evaluate_error_rate_alert(
    db: Session,
    *,
    service_id: int,
    service_name: str,
    error_rate: float,
    threshold: float | None = None,
) -> Alert | None:
    effective_threshold = (
        threshold if threshold is not None else settings.alert_error_rate_threshold
    )
    return evaluate_threshold_metric(
        db,
        service_id=service_id,
        service_name=service_name,
        metric_name="error_rate",
        observed_value=error_rate,
        threshold=effective_threshold,
        severity="high",
        label="Taux d'erreur",
    )


def evaluate_service_metrics(
    db: Session,
    *,
    service_id: int,
    service_name: str,
    sample: MetricSample,
) -> None:
    if sample.status == "down" or sample.availability < 1.0:
        create_availability_alert(
            db,
            service_id=service_id,
            service_name=service_name,
            reason=f"metrics status={sample.status}, availability={sample.availability}",
        )
    else:
        resolve_availability_alert(
            db, service_id=service_id, service_name=service_name
        )

    evaluate_error_rate_alert(
        db,
        service_id=service_id,
        service_name=service_name,
        error_rate=sample.error_rate,
    )
    evaluate_threshold_metric(
        db,
        service_id=service_id,
        service_name=service_name,
        metric_name="latency_avg_ms",
        observed_value=sample.latency_avg_ms,
        threshold=settings.alert_latency_avg_ms_threshold,
        severity="warning",
        label="Latence moyenne (ms)",
    )
    evaluate_threshold_metric(
        db,
        service_id=service_id,
        service_name=service_name,
        metric_name="latency_p95_ms",
        observed_value=sample.latency_p95_ms,
        threshold=settings.alert_latency_p95_ms_threshold,
        severity="high",
        label="Latence P95 (ms)",
    )
    from app.services.anomaly import evaluate_service_anomalies

    evaluate_service_anomalies(
        db,
        service_id=service_id,
        service_name=service_name,
        sample=sample,
    )
