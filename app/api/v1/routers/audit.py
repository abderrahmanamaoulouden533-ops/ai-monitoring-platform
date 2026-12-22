"""Audit logs endpoint (admin only)."""
from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps import require_role
from app.api.v1.schemas import AuditLogRead
from app.db.models import AuditLog, User
from app.db.session import get_db

router = APIRouter(prefix="/audit-logs", tags=["audit"])


@router.get("", response_model=list[AuditLogRead])
def list_audit_logs(
    username: str | None = Query(default=None),
    entity: str | None = Query(default=None),
    limit: int = Query(default=100, ge=1, le=500),
    db: Session = Depends(get_db),
    _current_user: User = Depends(require_role("admin")),
) -> list[AuditLog]:
    query = db.query(AuditLog).order_by(AuditLog.timestamp.desc(), AuditLog.id.desc())
    if username is not None:
        query = query.filter(AuditLog.username == username)
    if entity is not None:
        query = query.filter(AuditLog.entity == entity)
    return query.limit(limit).all()
