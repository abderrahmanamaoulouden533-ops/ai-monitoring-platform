"""Pydantic schemas for simulated service B."""
from __future__ import annotations

from pydantic import BaseModel, Field


class PredictRequest(BaseModel):
    text: str = Field(
        ...,
        min_length=1,
        max_length=2000,
        description="Texte a classer (spam ou ham).",
    )


class PredictResponse(BaseModel):
    label: str
    confidence: float = Field(ge=0.0, le=1.0)
    model_name: str
    model_version: str
    disclaimer: str


class FaultUpdate(BaseModel):
    latency_ms: float | None = Field(default=None, ge=0.0, le=10000.0)
    error_rate: float | None = Field(default=None, ge=0.0, le=1.0)
    down: bool | None = None


class FaultResponse(BaseModel):
    latency_ms: float
    error_rate: float
    down: bool


class MessageResponse(BaseModel):
    status: str
    detail: str
