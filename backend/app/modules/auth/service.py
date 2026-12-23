"""Auth service layer encapsulating persistence, hashing, and user file cleanup."""

from __future__ import annotations

import logging
from pathlib import Path

from fastapi import status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.errors import AppError
from app.core.security import (
    hash_password,
    needs_password_rehash,
    verify_password,
)
from app.db.models import UploadedImage, User

logger = logging.getLogger(__name__)


def register_user(db: Session, *, name: str, email: str, password: str) -> User:
    existing = db.scalar(select(User).where(User.email == email))
    if existing is not None:
        raise AppError(
            code="EMAIL_ALREADY_EXISTS",
            message="An account with this email already exists.",
            status_code=status.HTTP_409_CONFLICT,
        )

    user = User(
        name=name,
        email=email,
        password_hash=hash_password(password),
        token_version=0,
    )
    db.add(user)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise AppError(
            code="EMAIL_ALREADY_EXISTS",
            message="An account with this email already exists.",
            status_code=status.HTTP_409_CONFLICT,
        ) from None
    db.refresh(user)
    return user


def authenticate_user(db: Session, *, email: str, password: str) -> User:
    user = db.scalar(select(User).where(User.email == email))
    if user is None or not verify_password(password, user.password_hash):
        raise AppError(
            code="INVALID_CREDENTIALS",
            message="Invalid email or password.",
            status_code=status.HTTP_401_UNAUTHORIZED,
        )

    if needs_password_rehash(user.password_hash):
        user.password_hash = hash_password(password)
        db.commit()
        db.refresh(user)

    return user


def revoke_user_tokens(db: Session, user: User) -> None:
    user.token_version += 1
    db.commit()
    db.refresh(user)


def update_user_name(db: Session, user: User, *, name: str) -> User:
    user.name = name
    db.commit()
    db.refresh(user)
    return user


def change_user_password(
    db: Session, user: User, *, current_password: str, new_password: str
) -> User:
    if not verify_password(current_password, user.password_hash):
        raise AppError(
            code="INVALID_PASSWORD",
            message="Current password is incorrect.",
            status_code=status.HTTP_400_BAD_REQUEST,
        )
    if current_password == new_password:
        raise AppError(
            code="PASSWORD_UNCHANGED",
            message="New password must be different from the current password.",
            status_code=status.HTTP_400_BAD_REQUEST,
        )

    user.password_hash = hash_password(new_password)
    user.token_version += 1
    db.commit()
    db.refresh(user)
    return user


def _safe_delete_file(base_dir: Path, storage_key: str) -> None:
    """Delete a user file only if its resolved path stays inside base_dir."""
    try:
        resolved_base = base_dir.resolve()
        candidate = (resolved_base / storage_key).resolve()
        candidate.relative_to(resolved_base)
    except (ValueError, OSError):
        logger.warning("Skipped deleting path outside upload directory.")
        return

    try:
        if candidate.is_file():
            candidate.unlink()
    except OSError:
        logger.warning("Failed to remove uploaded file during account deletion.")


def delete_user_account(
    db: Session, user: User, *, password: str, settings: Settings
) -> None:
    if not verify_password(password, user.password_hash):
        raise AppError(
            code="INVALID_PASSWORD",
            message="Password confirmation is incorrect.",
            status_code=status.HTTP_400_BAD_REQUEST,
        )

    storage_keys = list(
        db.scalars(
            select(UploadedImage.storage_key).where(UploadedImage.user_id == user.id)
        ).all()
    )

    db.delete(user)
    db.commit()

    for key in storage_keys:
        _safe_delete_file(settings.upload_path, key)
