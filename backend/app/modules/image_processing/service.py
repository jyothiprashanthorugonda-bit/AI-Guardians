"""Secure image verification, EXIF-preserving inspection, safe re-encoding, and storage."""

from __future__ import annotations

import io
import os
import re
import uuid
import warnings
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from fastapi import status
from PIL import Image, ImageOps, UnidentifiedImageError

from app.core.errors import AppError
from app.modules.exif.service import extract_exif_from_bytes

MAX_UPLOAD_BYTES = 10 * 1024 * 1024  # 10 MB
MAX_IMAGE_PIXELS = 40_000_000  # 40 megapixels

_ALLOWED_FORMATS: dict[str, tuple[str, str]] = {
    "JPEG": ("jpg", "image/jpeg"),
    "PNG": ("png", "image/png"),
    "WEBP": ("webp", "image/webp"),
}

_SAFE_NAME_RE = re.compile(r"[^A-Za-z0-9._\- ]+")


@dataclass(frozen=True)
class ProcessedImage:
    storage_key: str
    original_filename: str
    content_type: str
    format: str
    width: int
    height: int
    size_bytes: int
    exif_data: dict[str, Any]
    safe_bytes: bytes = b""


def sanitize_display_filename(raw_name: str | None) -> str:
    if not raw_name:
        return "upload"
    base = os.path.basename(raw_name.replace("\\", "/")).strip()
    cleaned = _SAFE_NAME_RE.sub("_", base).strip(". ")
    return (cleaned or "upload")[:120]


def validate_and_process_image(
    *,
    raw_bytes: bytes,
    original_filename: str | None,
    upload_dir: Path,
) -> ProcessedImage:
    """Validate uploaded bytes by decoding with Pillow, read EXIF, re-encode safe copy."""
    if not raw_bytes:
        raise AppError(
            code="EMPTY_FILE",
            message="The uploaded file is empty.",
            status_code=status.HTTP_400_BAD_REQUEST,
        )

    if len(raw_bytes) > MAX_UPLOAD_BYTES:
        raise AppError(
            code="FILE_TOO_LARGE",
            message="Image exceeds the 10 MB maximum file size.",
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            details={"max_bytes": MAX_UPLOAD_BYTES, "received_bytes": len(raw_bytes)},
        )

    # Guard against decompression bombs before decoding.
    previous_max = Image.MAX_IMAGE_PIXELS
    Image.MAX_IMAGE_PIXELS = MAX_IMAGE_PIXELS
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            with Image.open(io.BytesIO(raw_bytes)) as probe:
                detected_format = (probe.format or "").upper()
                probe_width, probe_height = probe.size
                if probe_width <= 0 or probe_height <= 0:
                    raise AppError(
                        code="INVALID_IMAGE",
                        message="Uploaded file has invalid image dimensions.",
                        status_code=status.HTTP_400_BAD_REQUEST,
                    )
                if probe_width * probe_height > MAX_IMAGE_PIXELS:
                    raise AppError(
                        code="IMAGE_TOO_MANY_PIXELS",
                        message="Image exceeds the 40 megapixel limit.",
                        status_code=status.HTTP_400_BAD_REQUEST,
                        details={
                            "max_pixels": MAX_IMAGE_PIXELS,
                            "received_pixels": probe_width * probe_height,
                        },
                    )
                if detected_format not in _ALLOWED_FORMATS:
                    raise AppError(
                        code="UNSUPPORTED_IMAGE_FORMAT",
                        message="Only JPEG, PNG, and WebP images are supported.",
                        status_code=status.HTTP_400_BAD_REQUEST,
                    )
                # Force full decode to reject corrupt or renamed non-image files.
                probe.verify()
    except AppError:
        raise
    except (Image.DecompressionBombError, Image.DecompressionBombWarning):
        raise AppError(
            code="IMAGE_TOO_MANY_PIXELS",
            message="Image exceeds the 40 megapixel limit.",
            status_code=status.HTTP_400_BAD_REQUEST,
        ) from None
    except (UnidentifiedImageError, OSError, ValueError):
        raise AppError(
            code="INVALID_IMAGE",
            message="Uploaded file could not be decoded as a valid image.",
            status_code=status.HTTP_400_BAD_REQUEST,
        ) from None
    finally:
        Image.MAX_IMAGE_PIXELS = previous_max

    # Extract EXIF from original bytes BEFORE re-encoding strips metadata.
    exif_data = extract_exif_from_bytes(raw_bytes)

    ext, mime_type = _ALLOWED_FORMATS[detected_format]

    # Re-open and re-encode a clean display copy (strips metadata & trailing payloads).
    Image.MAX_IMAGE_PIXELS = MAX_IMAGE_PIXELS
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            with Image.open(io.BytesIO(raw_bytes)) as img:
                transposed = ImageOps.exif_transpose(img)
                safe_buffer = io.BytesIO()

                if detected_format == "JPEG":
                    if transposed.mode not in ("RGB", "L"):
                        transposed = transposed.convert("RGB")
                    transposed.save(safe_buffer, format="JPEG", quality=92, optimize=True)
                elif detected_format == "PNG":
                    if transposed.mode == "P":
                        transposed = transposed.convert("RGBA")
                    transposed.save(safe_buffer, format="PNG", optimize=True)
                else:  # WEBP
                    if transposed.mode not in ("RGB", "RGBA"):
                        transposed = transposed.convert("RGBA")
                    transposed.save(safe_buffer, format="WEBP", quality=90)

                width, height = transposed.size
                safe_bytes = safe_buffer.getvalue()
    except (Image.DecompressionBombError, Image.DecompressionBombWarning):
        raise AppError(
            code="IMAGE_TOO_MANY_PIXELS",
            message="Image exceeds the 40 megapixel limit.",
            status_code=status.HTTP_400_BAD_REQUEST,
        ) from None
    except (UnidentifiedImageError, OSError, ValueError):
        raise AppError(
            code="INVALID_IMAGE",
            message="Uploaded file could not be safely re-encoded.",
            status_code=status.HTTP_400_BAD_REQUEST,
        ) from None
    finally:
        Image.MAX_IMAGE_PIXELS = previous_max

    storage_key = f"{uuid.uuid4()}.{ext}"
    if not os.getenv("VERCEL"):
        resolved_base = upload_dir.resolve()
        resolved_base.mkdir(parents=True, exist_ok=True)
        destination = (resolved_base / storage_key).resolve()
        destination.relative_to(resolved_base)
        destination.write_bytes(safe_bytes)

    return ProcessedImage(
        storage_key=storage_key,
        original_filename=sanitize_display_filename(original_filename),
        content_type=mime_type,
        format=detected_format,
        width=width,
        height=height,
        size_bytes=len(safe_bytes),
        exif_data=exif_data,
        safe_bytes=safe_bytes,
    )


def resolve_stored_image_path(upload_dir: Path, storage_key: str) -> Path:
    """Resolve storage_key strictly inside upload_dir to prevent path traversal."""
    resolved_base = upload_dir.resolve()
    candidate = (resolved_base / storage_key).resolve()
    try:
        candidate.relative_to(resolved_base)
    except ValueError:
        raise AppError(
            code="NOT_FOUND",
            message="Image not found.",
            status_code=status.HTTP_404_NOT_FOUND,
        ) from None
    return candidate
