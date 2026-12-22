"""Authentication endpoints."""
from __future__ import annotations

import logging

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.api.v1.schemas import LoginRequest, TokenResponse, UserRead
from app.core.config import settings
from app.core.security import create_access_token, verify_password
from app.db.models import User
from app.db.session import get_db
from app.services.audit import log_audit

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/login", response_model=TokenResponse)
def login(payload: LoginRequest, db: Session = Depends(get_db)) -> TokenResponse:
    user = db.query(User).filter(User.username == payload.username).first()
    if user is None or not user.is_active:
        log_audit(
            db,
            username=payload.username,
            action="auth.login",
            entity="user",
            entity_id=user.id if user else None,
            details={"status": "failed", "reason": "unknown_or_inactive"},
        )
        logger.warning("Login failed (unknown or inactive user): %s", payload.username)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid credentials",
        )
    if not verify_password(payload.password, user.hashed_password):
        log_audit(
            db,
            username=payload.username,
            action="auth.login",
            entity="user",
            entity_id=user.id,
            details={"status": "failed", "reason": "wrong_password"},
        )
        logger.warning("Login failed (wrong password) for user: %s", payload.username)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid credentials",
        )
    token = create_access_token(subject=user.username, role=user.role)
    log_audit(
        db,
        username=user.username,
        action="auth.login",
        entity="user",
        entity_id=user.id,
        details={"status": "success"},
    )
    logger.info("Login success for user: %s (role=%s)", user.username, user.role)
    return TokenResponse(
        access_token=token,
        token_type="bearer",
        expires_in=settings.jwt_access_token_expire_minutes * 60,
        user=UserRead.model_validate(user),
    )


@router.get("/me", response_model=UserRead)
def me(current_user: User = Depends(get_current_user)) -> UserRead:
    return UserRead.model_validate(current_user)
