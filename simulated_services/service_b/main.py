"""Simulated AI service B: text classification with health, metrics and faults."""
from __future__ import annotations

import asyncio
import random
import time

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from simulated_services.service_b.faults import FaultStore
from simulated_services.service_b.metrics import MetricsStore
from simulated_services.service_b.model import SpamClassifier
from simulated_services.service_b.schemas import (
    FaultResponse,
    FaultUpdate,
    MessageResponse,
    PredictRequest,
    PredictResponse,
)

SERVICE_NAME = "service_b"
SERVICE_VERSION = "1.0.0"

DISCLAIMER = "Le score de confiance est indicatif et ne constitue pas une certitude."

app = FastAPI(
    title="Simulated AI Service B",
    version=SERVICE_VERSION,
    description="Service IA simule (classification de texte spam/ham) pour Mini-Projet 17.",
)

model = SpamClassifier()
metrics = MetricsStore()
faults = FaultStore()


@app.middleware("http")
async def fault_and_metrics_middleware(request: Request, call_next):
    path = request.url.path
    is_admin = path.startswith("/_admin")
    is_docs = path in ("/docs", "/redoc", "/openapi.json")
    tracked = not (is_admin or is_docs or path == "/metrics")

    fault = faults.snapshot()

    if tracked and fault.latency_ms > 0:
        await asyncio.sleep(fault.latency_ms / 1000.0)

    start = time.perf_counter()

    if fault.down and path in ("/health", "/metrics", "/predict"):
        if path == "/health":
            content = {
                "status": "unhealthy",
                "service": SERVICE_NAME,
                "version": SERVICE_VERSION,
                "detail": "Service down (injected fault)",
            }
        else:
            content = {
                "detail": "Service is temporarily down (injected fault)",
                "error_code": "SERVICE_DOWN",
            }
        response = JSONResponse(status_code=503, content=content)
    else:
        response = await call_next(request)

    duration_ms = (time.perf_counter() - start) * 1000.0

    if tracked:
        is_error = response.status_code >= 500
        metrics.record_request(duration_ms=duration_ms, is_error=is_error)
        if path == "/predict":
            metrics.record_predict_request(is_error=is_error)

    return response


@app.get("/health", tags=["meta"])
async def health() -> dict:
    return {
        "status": "healthy",
        "service": SERVICE_NAME,
        "version": SERVICE_VERSION,
        "uptime_seconds": round(metrics.uptime_seconds(), 2),
    }


@app.get("/metrics", tags=["monitoring"])
async def get_metrics() -> dict:
    fault = faults.snapshot()
    return metrics.snapshot(
        service=SERVICE_NAME,
        version=SERVICE_VERSION,
        down=fault.down,
        fault_latency_ms=fault.latency_ms,
        fault_error_rate=fault.error_rate,
    )


@app.post("/predict", response_model=PredictResponse, tags=["ai"])
async def predict(payload: PredictRequest):
    fault = faults.snapshot()
    if fault.error_rate > 0.0 and random.random() < fault.error_rate:
        return JSONResponse(
            status_code=500,
            content={
                "detail": "Injected artificial error",
                "error_code": "INJECTED_ERROR",
            },
        )

    label, confidence = model.predict(payload.text)
    metrics.record_prediction()
    return PredictResponse(
        label=label,
        confidence=round(confidence, 4),
        model_name=model.model_name,
        model_version=model.model_version,
        disclaimer=DISCLAIMER,
    )


@app.post("/_admin/fault", response_model=FaultResponse, tags=["admin-demo"])
async def set_fault(payload: FaultUpdate) -> FaultResponse:
    state = faults.update(
        latency_ms=payload.latency_ms,
        error_rate=payload.error_rate,
        down=payload.down,
    )
    return FaultResponse(
        latency_ms=state.latency_ms,
        error_rate=state.error_rate,
        down=state.down,
    )


@app.post("/_admin/fault/reset", response_model=FaultResponse, tags=["admin-demo"])
async def reset_fault() -> FaultResponse:
    state = faults.reset()
    return FaultResponse(
        latency_ms=state.latency_ms,
        error_rate=state.error_rate,
        down=state.down,
    )


@app.post("/_admin/metrics/reset", response_model=MessageResponse, tags=["admin-demo"])
async def reset_metrics() -> MessageResponse:
    metrics.reset()
    return MessageResponse(status="ok", detail="Metrics counters reset")
