"""Alerts endpoints."""
from __future__ import annotations

import logging
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.api.v1.schemas import AlertRead, AlertUpdate
from app.db.models import Alert, User
from app.db.session import get_db

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/alerts", tags=["alerts"])


@router.get("", response_model=list[AlertRead])
def list_alerts(
    status: str | None = Query(default=None),
    limit: int = Query(default=100, ge=1, le=500),
    db: Session = Depends(get_db),
    _current_user: User = Depends(get_current_user),
) -> list[Alert]:
    query = db.query(Alert).order_by(Alert.created_at.desc(), Alert.id.desc())
    if status is not None:
        query = query.filter(Alert.status == status)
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

    alert.status = payload.status
    if payload.status == "closed":
        alert.resolved_at = datetime.now(timezone.utc)
        alert.resolved_by = current_user.username
    elif payload.status == "open":
        alert.resolved_at = None
        alert.resolved_by = None

    db.commit()
    db.refresh(alert)
    logger.info(
        "Alert %s status updated to %s by %s",
        alert.id,
        payload.status,
        current_user.username,
    )
    return alert