"""Audit logging helper."""
from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any

from sqlalchemy.orm import Session

from app.db.models import AuditLog


def log_audit(
    db: Session,
    *,
    username: str,
    action: str,
    entity: str,
    entity_id: int | None = None,
    details: dict[str, Any] | None = None,
) -> AuditLog:
    entry = AuditLog(
        timestamp=datetime.now(timezone.utc),
        username=username,
        action=action,
        entity=entity,
        entity_id=entity_id,
        details=json.dumps(details, default=str) if details is not None else None,
    )
    db.add(entry)
    db.commit()
    db.refresh(entry)
    return entry
