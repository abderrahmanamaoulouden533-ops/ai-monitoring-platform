"""Service registry CRUD endpoints."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, require_role
from app.api.v1.schemas import ServiceCreate, ServiceRead, ServiceUpdate
from app.db.models import HealthCheck, Service, User
from app.db.session import get_db
from app.services.audit import log_audit

router = APIRouter(prefix="/services", tags=["services"])


def _to_service_read(db: Session, service: Service) -> ServiceRead:
    latest = (
        db.query(HealthCheck)
        .filter(HealthCheck.service_id == service.id)
        .order_by(HealthCheck.timestamp.desc(), HealthCheck.id.desc())
        .first()
    )
    return ServiceRead(
        id=service.id,
        name=service.name,
        base_url=service.base_url,
        description=service.description,
        service_type=service.service_type,
        enabled=service.enabled,
        created_at=service.created_at,
        updated_at=service.updated_at,
        latest_status=latest.status if latest else None,
        last_seen=latest.timestamp if latest else None,
    )


@router.post("", response_model=ServiceRead, status_code=201)
def create_service(
    payload: ServiceCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role("admin")),
) -> ServiceRead:
    existing = db.query(Service).filter(Service.name == payload.name).first()
    if existing is not None:
        raise HTTPException(
            status_code=409,
            detail=f"Service with name '{payload.name}' already exists",
        )

    service = Service(
        name=payload.name,
        base_url=payload.base_url,
        description=payload.description,
        service_type=payload.service_type,
        enabled=payload.enabled,
    )
    db.add(service)
    db.commit()
    db.refresh(service)

    log_audit(
        db,
        username=current_user.username,
        action="service.create",
        entity="service",
        entity_id=service.id,
        details={"name": service.name, "base_url": service.base_url},
    )
    return _to_service_read(db, service)


@router.get("", response_model=list[ServiceRead])
def list_services(
    enabled: bool | None = Query(default=None),
    db: Session = Depends(get_db),
    _current_user: User = Depends(get_current_user),
) -> list[ServiceRead]:
    query = db.query(Service).order_by(Service.id)
    if enabled is not None:
        query = query.filter(Service.enabled.is_(enabled))
    services = query.all()
    return [_to_service_read(db, service) for service in services]


@router.get("/{service_id}", response_model=ServiceRead)
def get_service(
    service_id: int,
    db: Session = Depends(get_db),
    _current_user: User = Depends(get_current_user),
) -> ServiceRead:
    service = db.get(Service, service_id)
    if service is None:
        raise HTTPException(status_code=404, detail="Service not found")
    return _to_service_read(db, service)


@router.patch("/{service_id}", response_model=ServiceRead)
def update_service(
    service_id: int,
    payload: ServiceUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role("admin")),
) -> ServiceRead:
    service = db.get(Service, service_id)
    if service is None:
        raise HTTPException(status_code=404, detail="Service not found")

    update_data = payload.model_dump(exclude_unset=True)

    new_name = update_data.get("name")
    if new_name is not None and new_name != service.name:
        conflict = (
            db.query(Service)
            .filter(Service.name == new_name, Service.id != service_id)
            .first()
        )
        if conflict is not None:
            raise HTTPException(
                status_code=409,
                detail=f"Service with name '{new_name}' already exists",
            )

    for field, value in update_data.items():
        setattr(service, field, value)

    db.commit()
    db.refresh(service)

    log_audit(
        db,
        username=current_user.username,
        action="service.update",
        entity="service",
        entity_id=service.id,
        details={"updated_fields": sorted(update_data.keys())},
    )
    return _to_service_read(db, service)


@router.delete("/{service_id}", status_code=204)
def delete_service(
    service_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role("admin")),
) -> Response:
    service = db.get(Service, service_id)
    if service is None:
        raise HTTPException(status_code=404, detail="Service not found")

    service_name = service.name
    db.delete(service)
    db.commit()

    log_audit(
        db,
        username=current_user.username,
        action="service.delete",
        entity="service",
        entity_id=service_id,
        details={"name": service_name},
    )
    return Response(status_code=204)
