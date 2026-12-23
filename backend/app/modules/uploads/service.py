"""Upload persistence, ownership enforcement, and Deliverable 2 vision runner."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

from fastapi import status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.errors import AppError
from app.db.models import UploadedImage, User
from app.modules.exif.service import MISSING_EXIF_NOTE
from app.modules.image_processing.service import (
    resolve_stored_image_path,
    validate_and_process_image,
)
from app.providers.errors import ProviderError
from app.providers.interfaces import ReverseImageProvider, VisionProvider
from app.providers.reverse_image import (
    REVERSE_IMAGE_UNAVAILABLE_LIMITATION,
    build_reverse_image_provider,
)
from app.providers.vision import build_vision_provider


def create_uploaded_image(
    *,
    db: Session,
    user: User,
    raw_bytes: bytes,
    original_filename: str | None,
    settings: Settings,
) -> UploadedImage:
    processed = validate_and_process_image(
        raw_bytes=raw_bytes,
        original_filename=original_filename,
        upload_dir=settings.upload_path,
    )
    record = UploadedImage(
        user_id=user.id,
        storage_key=processed.storage_key,
        original_filename=processed.original_filename,
        content_type=processed.content_type,
        format=processed.format,
        width=processed.width,
        height=processed.height,
        size_bytes=processed.size_bytes,
        exif_json=processed.exif_data,
        vision_json={},
        image_bytes=processed.safe_bytes if os.getenv("VERCEL") else None,
    )
    db.add(record)
    db.commit()
    db.refresh(record)
    return record


def get_owned_image(db: Session, *, user: User, image_id: str) -> UploadedImage:
    record = db.scalar(
        select(UploadedImage).where(
            UploadedImage.id == image_id,
            UploadedImage.user_id == user.id,
        )
    )
    if record is None:
        # Always return 404 for missing or another user's resource.
        raise AppError(
            code="NOT_FOUND",
            message="Image not found.",
            status_code=status.HTTP_404_NOT_FOUND,
        )
    return record


def get_owned_image_file(
    db: Session, *, user: User, image_id: str, settings: Settings
) -> tuple[UploadedImage, Path]:
    record = get_owned_image(db, user=user, image_id=image_id)
    file_path = resolve_stored_image_path(settings.upload_path, record.storage_key)
    if not file_path.is_file():
        raise AppError(
            code="NOT_FOUND",
            message="Image file not found.",
            status_code=status.HTTP_404_NOT_FOUND,
        )
    return record, file_path


def get_owned_image_bytes(
    db: Session, *, user: User, image_id: str, settings: Settings
) -> tuple[UploadedImage, bytes]:
    record = get_owned_image(db, user=user, image_id=image_id)
    if record.image_bytes is not None:
        return record, bytes(record.image_bytes)
    file_path = resolve_stored_image_path(settings.upload_path, record.storage_key)
    if not file_path.is_file():
        raise AppError(
            code="NOT_FOUND",
            message="Image file not found.",
            status_code=status.HTTP_404_NOT_FOUND,
        )
    return record, file_path.read_bytes()


def _default_metadata_payload(exif_json: dict[str, Any]) -> dict[str, Any]:
    if not exif_json:
        return {
            "available": False,
            "status": "UNKNOWN",
            "fields": {},
            "geolocation": None,
            "software_hint": None,
            "note": MISSING_EXIF_NOTE,
        }
    return {
        "available": bool(exif_json.get("available", False)),
        "status": str(exif_json.get("status", "UNKNOWN")),
        "fields": dict(exif_json.get("fields") or {}),
        "geolocation": exif_json.get("geolocation"),
        "software_hint": exif_json.get("software_hint"),
        "note": str(exif_json.get("note") or MISSING_EXIF_NOTE),
    }


def _default_vision_payload(vision_json: dict[str, Any]) -> tuple[dict[str, Any], list[str]]:
    if not vision_json:
        return (
            {
                "available": False,
                "mode": "DEVELOPMENT",
                "provider": None,
                "objects": [],
                "landmarks": [],
                "ocr_text": "",
                "scene": "",
                "manipulation_hints": [],
                "earlier_appearances": [],
                "observation_note": (
                    "Vision analysis has not been run for this image yet."
                ),
            },
            [REVERSE_IMAGE_UNAVAILABLE_LIMITATION],
        )

    limitations = list(vision_json.get("limitations") or [])
    payload = {
        "available": bool(vision_json.get("available", False)),
        "mode": str(vision_json.get("mode", "DEVELOPMENT")),
        "provider": vision_json.get("provider"),
        "objects": list(vision_json.get("objects") or []),
        "landmarks": list(vision_json.get("landmarks") or []),
        "ocr_text": str(vision_json.get("ocr_text") or ""),
        "scene": str(vision_json.get("scene") or ""),
        "manipulation_hints": list(vision_json.get("manipulation_hints") or []),
        "earlier_appearances": list(vision_json.get("earlier_appearances") or []),
        "observation_note": str(
            vision_json.get("observation_note")
            or "Visual findings are AI model observations, not forensic proof."
        ),
    }
    return payload, limitations


def build_inspection_response(record: UploadedImage) -> dict[str, Any]:
    metadata = _default_metadata_payload(record.exif_json)
    vision, limitations = _default_vision_payload(record.vision_json)
    return {
        "image_id": record.id,
        "width": record.width,
        "height": record.height,
        "format": record.format,
        "size_bytes": record.size_bytes,
        "metadata": metadata,
        "vision": vision,
        "limitations": limitations,
    }


def run_image_vision_analysis(
    *,
    db: Session,
    user: User,
    image_id: str,
    settings: Settings,
    vision_provider: VisionProvider | None = None,
    reverse_image_provider: ReverseImageProvider | None = None,
) -> dict[str, Any]:
    record, image_bytes = get_owned_image_bytes(
        db, user=user, image_id=image_id, settings=settings
    )

    active_vision = (
        vision_provider
        if vision_provider is not None
        else build_vision_provider(settings)
    )
    active_reverse = (
        reverse_image_provider
        if reverse_image_provider is not None
        else build_reverse_image_provider(settings)
    )

    limitations: list[str] = []
    if active_vision is None:
        vision_state: dict[str, Any] = {
            "available": False,
            "mode": "DEVELOPMENT",
            "provider": None,
            "objects": [],
            "landmarks": [],
            "ocr_text": "",
            "scene": "",
            "manipulation_hints": [],
            "observation_note": (
                "Vision provider is not configured. Add LLM_API_KEY (or OPENAI_API_KEY "
                "with VISION_PROVIDER=openai) in backend/.env to enable live visual analysis."
            ),
        }
        limitations.append(
            f"Vision analysis unavailable: {settings.vision_provider} API key is not configured."
        )
    else:
        try:
            obs = active_vision.analyze_image(
                image_bytes=image_bytes, mime_type=record.content_type
            )
            vision_state = {
                "available": True,
                "mode": "LIVE",
                "provider": obs.get("provider"),
                "objects": obs.get("objects", []),
                "landmarks": obs.get("landmarks", []),
                "ocr_text": obs.get("ocr_text", ""),
                "scene": obs.get("scene", ""),
                "manipulation_hints": obs.get("manipulation_hints", []),
                "observation_note": obs.get(
                    "observation_note",
                    "Visual findings, OCR text, and manipulation hints are AI model observations, not forensic proof.",
                ),
            }
        except ProviderError as exc:
            raise AppError(
                code="VISION_PROVIDER_ERROR",
                message=f"Vision analysis failed: {exc.message}",
                status_code=status.HTTP_502_BAD_GATEWAY,
                details={"provider": exc.provider},
            ) from exc

    earlier_appearances: list[dict[str, Any]] = []
    if active_reverse is None:
        limitations.append(REVERSE_IMAGE_UNAVAILABLE_LIMITATION)
    else:
        try:
            earlier_appearances = active_reverse.find_earlier_appearances(
                image_bytes=image_bytes, mime_type=record.content_type
            )
        except ProviderError:
            limitations.append(
                "Reverse image search failed; earlier appearances could not be verified."
            )

    vision_state["earlier_appearances"] = earlier_appearances
    vision_state["limitations"] = limitations
    record.vision_json = vision_state
    db.commit()
    db.refresh(record)
    return build_inspection_response(record)
