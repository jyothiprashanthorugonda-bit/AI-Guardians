"""Upload and owner-only image retrieval/inspection API routes."""

from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Depends, File, Request, UploadFile, status
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.errors import AppError
from app.core.security import client_ip, rate_limiter
from app.db.models import User
from app.db.session import get_db
from app.modules.auth.deps import get_current_user
from app.modules.image_processing.service import MAX_UPLOAD_BYTES
from app.modules.uploads.schemas import ImageInspectionResponse, UploadResponse
from app.modules.uploads.service import (
    build_inspection_response,
    create_uploaded_image,
    get_owned_image,
    get_owned_image_file,
    run_image_vision_analysis,
)

verify_upload_router = APIRouter(prefix="/verify", tags=["verify"])
images_router = APIRouter(prefix="/images", tags=["images"])


@verify_upload_router.post(
    "/upload",
    response_model=UploadResponse,
    status_code=status.HTTP_201_CREATED,
)
async def upload_image(
    request: Request,
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> UploadResponse:
    rate_limiter.check(
        bucket="verify_upload",
        key=client_ip(request),
        max_requests=settings.rate_limit_upload_requests,
        window_seconds=settings.rate_limit_upload_window_seconds,
    )

    # Read at most MAX_UPLOAD_BYTES + 1 bytes to prevent unbounded memory consumption.
    raw_bytes = await file.read(MAX_UPLOAD_BYTES + 1)
    if len(raw_bytes) > MAX_UPLOAD_BYTES:
        raise AppError(
            code="FILE_TOO_LARGE",
            message="Image exceeds the 10 MB maximum file size.",
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            details={"max_bytes": MAX_UPLOAD_BYTES},
        )

    record = create_uploaded_image(
        db=db,
        user=current_user,
        raw_bytes=raw_bytes,
        original_filename=file.filename,
        settings=settings,
    )
    return UploadResponse(
        image_id=record.id,
        width=record.width,
        height=record.height,
        format=record.format,
        size_bytes=record.size_bytes,
    )


@images_router.get("/{image_id}")
def get_image(
    image_id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> FileResponse:
    record, file_path = get_owned_image_file(
        db, user=current_user, image_id=str(image_id), settings=settings
    )
    return FileResponse(
        path=str(file_path),
        media_type=record.content_type,
        headers={
            "X-Content-Type-Options": "nosniff",
            "Cache-Control": "private, no-store",
        },
    )


@images_router.get("/{image_id}/metadata", response_model=ImageInspectionResponse)
def get_image_metadata(
    image_id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ImageInspectionResponse:
    record = get_owned_image(db, user=current_user, image_id=str(image_id))
    return ImageInspectionResponse(**build_inspection_response(record))


@images_router.post("/{image_id}/vision", response_model=ImageInspectionResponse)
def analyze_image_vision(
    image_id: UUID,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> ImageInspectionResponse:
    rate_limiter.check(
        bucket="verify_analyze",
        key=client_ip(request),
        max_requests=settings.rate_limit_analyze_requests,
        window_seconds=settings.rate_limit_analyze_window_seconds,
    )
    result = run_image_vision_analysis(
        db=db,
        user=current_user,
        image_id=str(image_id),
        settings=settings,
    )
    return ImageInspectionResponse(**result)
