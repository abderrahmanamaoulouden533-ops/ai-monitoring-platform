"""Read-only services listing for step 3 (full CRUD arrives in step 4)."""
from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.v1.schemas import ServiceRead
from app.db.models import HealthCheck, Service
from app.db.session import get_db

router = APIRouter(prefix="/services", tags=["services"])


@router.get("", response_model=list[ServiceRead])
def list_services(db: Session = Depends(get_db)) -> list[ServiceRead]:
    services = db.query(Service).order_by(Service.id).all()
    result: list[ServiceRead] = []
    for service in services:
        latest = (
            db.query(HealthCheck)
            .filter(HealthCheck.service_id == service.id)
            .order_by(HealthCheck.timestamp.desc(), HealthCheck.id.desc())
            .first()
        )
        result.append(
            ServiceRead(
                id=service.id,
                name=service.name,
                base_url=service.base_url,
                enabled=service.enabled,
                latest_status=latest.status if latest else None,
                last_seen=latest.timestamp if latest else None,
            )
        )
    return result