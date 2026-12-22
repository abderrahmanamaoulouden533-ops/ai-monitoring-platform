"""Overall platform health endpoint."""
from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.api.v1.schemas import OverallHealth
from app.db.models import Alert, HealthCheck, Service, User
from app.db.session import get_db

router = APIRouter(prefix="/health", tags=["health"])


@router.get("/overall", response_model=OverallHealth)
def overall_health(
    db: Session = Depends(get_db),
    _current_user: User = Depends(get_current_user),
) -> OverallHealth:
    services = (
        db.query(Service)
        .filter(Service.enabled.is_(True))
        .order_by(Service.id)
        .all()
    )
    healthy = 0
    unhealthy = 0
    unknown = 0

    for service in services:
        latest = (
            db.query(HealthCheck)
            .filter(HealthCheck.service_id == service.id)
            .order_by(HealthCheck.timestamp.desc(), HealthCheck.id.desc())
            .first()
        )
        if latest is None:
            unknown += 1
        elif latest.status == "healthy":
            healthy += 1
        else:
            unhealthy += 1

    open_alerts = db.query(Alert).filter(Alert.status == "open").count()
    total = len(services)

    if total == 0:
        overall = "unknown"
    elif unhealthy == 0 and unknown == 0 and open_alerts == 0:
        overall = "healthy"
    elif unhealthy == total:
        overall = "unhealthy"
    else:
        overall = "degraded"

    return OverallHealth(
        total_services=total,
        healthy_services=healthy,
        unhealthy_services=unhealthy,
        unknown_services=unknown,
        open_alerts=open_alerts,
        overall_status=overall,
        timestamp=datetime.now(timezone.utc),
    )