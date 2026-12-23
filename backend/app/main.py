"""FastAPI application entrypoint for VeritasAI."""

from __future__ import annotations

import logging
import os
from contextlib import asynccontextmanager
from collections.abc import AsyncIterator

from fastapi import FastAPI, Request, Response, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import update
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.errors import error_payload, register_exception_handlers
from app.core.logging import configure_logging
from app.core.security import STATE_CHANGING_METHODS, is_origin_allowed
from app.db.base import Base, utc_now
from app.db.models import VerificationReport
from app.db.session import SessionLocal, engine
from app.modules.auth.router import router as auth_router
from app.modules.chat.router import chat_router
from app.modules.health.router import router as health_router
from app.modules.reports.router import dashboard_router, verify_reports_router
from app.modules.uploads.router import images_router, verify_upload_router

logger = logging.getLogger(__name__)


def mark_stale_jobs_failed(db: Session) -> int:
    """Mark PENDING/PROCESSING reports left behind by a previous process crash as FAILED."""
    stmt = (
        update(VerificationReport)
        .where(VerificationReport.status.in_(("PENDING", "PROCESSING")))
        .values(
            status="FAILED",
            error_code="SERVER_RESTART",
            error_message="Analysis was interrupted by a server restart. Please retry.",
            completed_at=utc_now(),
        )
    )
    result = db.execute(stmt)
    db.commit()
    return int(result.rowcount or 0)


def create_app(settings_override: Settings | None = None) -> FastAPI:
    settings = settings_override or get_settings()
    configure_logging(settings.log_level)

    @asynccontextmanager
    async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
        try:
            settings.upload_path.mkdir(parents=True, exist_ok=True)
        except OSError:
            logger.info("Skipping upload directory creation on read-only filesystem.")

        if os.getenv("VERCEL"):
            try:
                Base.metadata.create_all(bind=engine)
            except Exception as exc:
                if "already exists" in str(exc).lower():
                    logger.info("Database tables already initialized.")
                else:
                    logger.exception("Could not initialize database tables on startup.")
        else:
            try:
                with SessionLocal() as db:
                    stale_count = mark_stale_jobs_failed(db)
                    if stale_count:
                        logger.warning(
                            "Marked %d stale PENDING/PROCESSING verification job(s) as FAILED.",
                            stale_count,
                        )
            except Exception:
                # Database tables may not exist yet before running `alembic upgrade head`.
                logger.info("Skipping stale-job recovery (database not initialized yet).")
        yield

    app = FastAPI(
        title="VeritasAI API",
        version="0.1.0",
        description="AI-assisted image and caption verification API.",
        docs_url="/api/docs" if settings.app_env != "production" else None,
        redoc_url=None,
        openapi_url="/api/openapi.json" if settings.app_env != "production" else None,
        lifespan=lifespan,
    )

    if settings_override is not None:
        app.dependency_overrides[get_settings] = lambda: settings_override

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.allowed_origins_list,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Content-Type", "Accept"],
    )

    @app.middleware("http")
    async def origin_and_security_headers_middleware(
        request: Request, call_next
    ) -> Response:
        if request.method in STATE_CHANGING_METHODS:
            origin = request.headers.get("origin")
            if origin is not None and not is_origin_allowed(origin, settings):
                return JSONResponse(
                    status_code=status.HTTP_403_FORBIDDEN,
                    content=error_payload(
                        "FORBIDDEN_ORIGIN",
                        "Request origin is not allowed.",
                        {},
                    ),
                )

        response: Response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        response.headers["Permissions-Policy"] = (
            "camera=(), microphone=(), geolocation=()"
        )
        return response

    register_exception_handlers(app)

    app.include_router(health_router, prefix="/api")
    app.include_router(auth_router, prefix="/api")
    app.include_router(chat_router, prefix="/api")
    app.include_router(verify_upload_router, prefix="/api")
    app.include_router(verify_reports_router, prefix="/api")
    app.include_router(images_router, prefix="/api")
    app.include_router(dashboard_router, prefix="/api")

    return app


app = create_app()
