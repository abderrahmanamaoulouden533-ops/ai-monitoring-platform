"""Pydantic schemas for simulated service A."""
from __future__ import annotations

import math

from pydantic import BaseModel, Field, field_validator


class PredictRequest(BaseModel):
    features: list[float] = Field(
        ...,
        min_length=4,
        max_length=4,
        description="Quatre caractéristiques numériques (dataset Iris).",
    )

    @field_validator("features")
    @classmethod
    def features_must_be_finite(cls, value: list[float]) -> list[float]:
        if any(not math.isfinite(x) for x in value):
            raise ValueError("All features must be finite numbers")
        return value


class PredictResponse(BaseModel):
    predicted_class: int
    class_name: str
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