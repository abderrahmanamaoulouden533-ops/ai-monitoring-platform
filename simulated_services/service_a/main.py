"""Simulated AI service A: health, metrics, prediction and fault injection."""
from __future__ import annotations

import asyncio
import random
import time

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from simulated_services.service_a.faults import FaultStore
from simulated_services.service_a.metrics import MetricsStore
from simulated_services.service_a.model import IrisModel
from simulated_services.service_a.schemas import (
    FaultResponse,
    FaultUpdate,
    MessageResponse,
    PredictRequest,
    PredictResponse,
)

SERVICE_NAME = "service_a"
SERVICE_VERSION = "1.0.0"

DISCLAIMER = "Le score de confiance est indicatif et ne constitue pas une certitude."

app = FastAPI(
    title="Simulated AI Service A",
    version=SERVICE_VERSION,
    description="Service IA simulé pour la plateforme de monitoring (Mini-Projet 17).",
)

model = IrisModel()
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

    predicted_class, class_name, confidence = model.predict(payload.features)
    metrics.record_prediction()
    return PredictResponse(
        predicted_class=predicted_class,
        class_name=class_name,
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