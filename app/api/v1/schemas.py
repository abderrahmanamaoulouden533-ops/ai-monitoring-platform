"""Pydantic response and request schemas for API v1."""
from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict


class ServiceRead(BaseModel):
    id: int
    name: str
    base_url: str
    enabled: bool
    latest_status: str | None = None
    last_seen: datetime | None = None


class MetricSampleRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    service_id: int
    timestamp: datetime
    requests_total: int
    errors_total: int
    error_rate: float
    latency_avg_ms: float
    latency_p95_ms: float
    predictions_total: int
    availability: float
    status: str


class AlertRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    service_id: int
    created_at: datetime
    type: str
    metric_name: str
    severity: str
    message: str
    observed_value: float | None
    threshold_value: float | None
    status: str
    resolved_at: datetime | None
    resolved_by: str | None


class AlertUpdate(BaseModel):
    status: Literal["open", "acknowledged", "ignored", "closed"]


class OverallHealth(BaseModel):
    total_services: int
    healthy_services: int
    unhealthy_services: int
    unknown_services: int
    open_alerts: int
    overall_status: str
    timestamp: datetime