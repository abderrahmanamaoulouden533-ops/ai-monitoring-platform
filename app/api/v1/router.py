"""Aggregates all v1 routers."""
from fastapi import APIRouter

from app.api.v1.routers import alerts, audit, auth, health, metrics, services

api_router = APIRouter()
api_router.include_router(auth.router)
api_router.include_router(health.router)
api_router.include_router(services.router)
api_router.include_router(metrics.router)
api_router.include_router(alerts.router)
api_router.include_router(audit.router)
