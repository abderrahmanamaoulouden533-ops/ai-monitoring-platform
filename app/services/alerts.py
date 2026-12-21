"""Simple threshold alerting with open-alert deduplication (step 3)."""
from __future__ import annotations

from sqlalchemy.orm import Session

from app.db.models import Alert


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
            Alert.status == "open",
        )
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


def evaluate_error_rate_alert(
    db: Session,
    *,
    service_id: int,
    service_name: str,
    error_rate: float,
    threshold: float,
) -> Alert | None:
    if error_rate > threshold:
        return create_or_update_open_alert(
            db,
            service_id=service_id,
            alert_type="threshold",
            metric_name="error_rate",
            severity="high",
            message=(
                f"Taux d'erreur eleve pour {service_name}: "
                f"{error_rate:.4f} > seuil {threshold:.4f}"
            ),
            observed_value=error_rate,
            threshold_value=threshold,
        )
    return None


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