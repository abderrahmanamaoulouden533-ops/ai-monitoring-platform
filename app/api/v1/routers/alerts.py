"""Alerts endpoints with lifecycle transitions and filtering."""
from __future__ import annotations

import logging
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.api.v1.schemas import AlertRead, AlertUpdate
from app.db.models import Alert, User
from app.db.session import get_db
from app.services.audit import log_audit

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/alerts", tags=["alerts"])

ALLOWED_TRANSITIONS: dict[str, set[str]] = {
    "open": {"acknowledged", "ignored", "closed"},
    "acknowledged": {"closed", "ignored", "open"},
    "ignored": {"open", "closed"},
    "closed": {"open"},
}


@router.get("", response_model=list[AlertRead])
def list_alerts(
    status: str | None = Query(default=None),
    service_id: int | None = Query(default=None),
    severity: str | None = Query(default=None),
    metric_name: str | None = Query(default=None),
    since: datetime | None = Query(default=None),
    until: datetime | None = Query(default=None),
    limit: int = Query(default=100, ge=1, le=500),
    db: Session = Depends(get_db),
    _current_user: User = Depends(get_current_user),
) -> list[Alert]:
    query = db.query(Alert).order_by(Alert.created_at.desc(), Alert.id.desc())
    if status is not None:
        query = query.filter(Alert.status == status)
    if service_id is not None:
        query = query.filter(Alert.service_id == service_id)
    if severity is not None:
        query = query.filter(Alert.severity == severity)
    if metric_name is not None:
        query = query.filter(Alert.metric_name == metric_name)
    if since is not None:
        query = query.filter(Alert.created_at >= since)
    if until is not None:
        query = query.filter(Alert.created_at <= until)
    return query.limit(limit).all()


@router.patch("/{alert_id}", response_model=AlertRead)
def update_alert(
    alert_id: int,
    payload: AlertUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Alert:
    alert = db.get(Alert, alert_id)
    if alert is None:
        raise HTTPException(status_code=404, detail="Alert not found")

    if payload.status not in ALLOWED_TRANSITIONS.get(alert.status, set()):
        raise HTTPException(
            status_code=409,
            detail=(
                f"Invalid status transition from '{alert.status}' "
                f"to '{payload.status}'"
            ),
        )

    old_status = alert.status
    alert.status = payload.status
    if payload.status == "closed":
        alert.resolved_at = datetime.now(timezone.utc)
        alert.resolved_by = current_user.username
    elif payload.status == "open":
        alert.resolved_at = None
        alert.resolved_by = None

    db.commit()
    db.refresh(alert)

    log_audit(
        db,
        username=current_user.username,
        action=f"alert.{payload.status}",
        entity="alert",
        entity_id=alert.id,
        details={"from": old_status, "to": payload.status},
    )
    logger.info(
        "Alert %s status updated from %s to %s by %s",
        alert.id,
        old_status,
        payload.status,
        current_user.username,
    )
    return alert
