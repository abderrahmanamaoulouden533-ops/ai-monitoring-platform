"""Metrics history endpoint for a given service."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.api.v1.schemas import MetricSampleRead
from app.db.models import MetricSample, Service
from app.db.session import get_db

router = APIRouter(prefix="/services", tags=["metrics"])


@router.get("/{service_id}/metrics", response_model=list[MetricSampleRead])
def get_service_metrics(
    service_id: int,
    limit: int = Query(default=50, ge=1, le=500),
    db: Session = Depends(get_db),
) -> list[MetricSample]:
    service = db.get(Service, service_id)
    if service is None:
        raise HTTPException(status_code=404, detail="Service not found")
    return (
        db.query(MetricSample)
        .filter(MetricSample.service_id == service_id)
        .order_by(MetricSample.timestamp.desc(), MetricSample.id.desc())
        .limit(limit)
        .all()
    )