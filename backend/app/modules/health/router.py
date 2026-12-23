"""Health endpoint reporting DB and external provider readiness without exposing secrets."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Response, status
from pydantic import BaseModel
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.db.session import get_db
from app.providers.status import get_provider_status

router = APIRouter(tags=["health"])


class ProviderReadiness(BaseModel):
    llm: str
    search: str
    reverse_image: str


class HealthResponse(BaseModel):
    status: str
    database: str
    providers: ProviderReadiness


@router.get("/health", response_model=HealthResponse)
def health_check(
    response: Response,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> HealthResponse:
    try:
        db.execute(text("SELECT 1"))
        db_ok = True
    except Exception:
        db_ok = False
    if not db_ok:
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    return HealthResponse(
        status="ok" if db_ok else "degraded",
        database="ok" if db_ok else "error",
        providers=ProviderReadiness(**get_provider_status(settings)),
    )
