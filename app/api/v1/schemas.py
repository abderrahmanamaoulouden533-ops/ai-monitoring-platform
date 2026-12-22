"""Pydantic response and request schemas for API v1."""
from __future__ import annotations

from datetime import datetime
from typing import Literal
from urllib.parse import urlparse

from pydantic import BaseModel, ConfigDict, Field, field_validator


class LoginRequest(BaseModel):
    username: str = Field(min_length=1, max_length=100)
    password: str = Field(min_length=1, max_length=255)


class UserRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    username: str
    role: str
    is_active: bool
    created_at: datetime


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int
    user: UserRead


class ServiceCreate(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    base_url: str = Field(min_length=1, max_length=255)
    description: str | None = None
    service_type: str = Field(default="ai", min_length=1, max_length=50)
    enabled: bool = True

    @field_validator("name")
    @classmethod
    def validate_name(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise ValueError("Name must not be blank")
        return stripped

    @field_validator("base_url")
    @classmethod
    def validate_base_url(cls, value: str) -> str:
        stripped = value.strip()
        parsed = urlparse(stripped)
        if parsed.scheme not in ("http", "https") or not parsed.netloc:
            raise ValueError("base_url must be a valid http(s) URL")
        return stripped.rstrip("/")


class ServiceUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=100)
    base_url: str | None = Field(default=None, min_length=1, max_length=255)
    description: str | None = None
    service_type: str | None = Field(default=None, min_length=1, max_length=50)
    enabled: bool | None = None

    @field_validator("name")
    @classmethod
    def validate_name(cls, value: str | None) -> str | None:
        if value is None:
            return None
        stripped = value.strip()
        if not stripped:
            raise ValueError("Name must not be blank")
        return stripped

    @field_validator("base_url")
    @classmethod
    def validate_base_url(cls, value: str | None) -> str | None:
        if value is None:
            return None
        stripped = value.strip()
        parsed = urlparse(stripped)
        if parsed.scheme not in ("http", "https") or not parsed.netloc:
            raise ValueError("base_url must be a valid http(s) URL")
        return stripped.rstrip("/")


class ServiceRead(BaseModel):
    id: int
    name: str
    base_url: str
    description: str | None = None
    service_type: str = "ai"
    enabled: bool
    created_at: datetime | None = None
    updated_at: datetime | None = None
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


class AuditLogRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    timestamp: datetime
    username: str
    action: str
    entity: str
    entity_id: int | None = None
    details: str | None = None
