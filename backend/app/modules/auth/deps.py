"""FastAPI dependencies for cookie-authenticated user lookup."""

from __future__ import annotations

from fastapi import Depends, Request, status
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.errors import AppError
from app.core.security import decode_access_token
from app.db.models import User
from app.db.session import get_db


def get_current_user(
    request: Request,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> User:
    token = request.cookies.get(settings.cookie_name)
    if not token:
        raise AppError(
            code="UNAUTHORIZED",
            message="Authentication required.",
            status_code=status.HTTP_401_UNAUTHORIZED,
        )

    payload = decode_access_token(token, settings)
    if payload is None:
        raise AppError(
            code="UNAUTHORIZED",
            message="Session is invalid or expired.",
            status_code=status.HTTP_401_UNAUTHORIZED,
        )

    user_id = payload.get("sub")
    token_version = payload.get("ver")
    if not isinstance(user_id, str) or not isinstance(token_version, int):
        raise AppError(
            code="UNAUTHORIZED",
            message="Session is invalid or expired.",
            status_code=status.HTTP_401_UNAUTHORIZED,
        )

    user = db.get(User, user_id)
    if user is None or user.token_version != token_version:
        raise AppError(
            code="UNAUTHORIZED",
            message="Session is invalid or expired.",
            status_code=status.HTTP_401_UNAUTHORIZED,
        )
    return user
