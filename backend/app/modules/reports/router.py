"""Verification analysis, report history, retrieval, deletion, and dashboard stats routes.

ROUTING NOTE: GET /verify/history is declared BEFORE GET /verify/{report_id}
and report_id is strictly typed as UUID.
"""

from __future__ import annotations

import os
from uuid import UUID

from fastapi import APIRouter, BackgroundTasks, Depends, Query, Request, Response, status
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.security import client_ip, rate_limiter
from app.db.models import User
from app.db.session import create_session_factory, get_db
from app.modules.auth.deps import get_current_user
from app.modules.orchestrator.service import execute_verification_pipeline
from app.modules.reports.schemas import (
    AnalyzeRequest,
    AnalyzeResponse,
    DashboardStatsResponse,
    HistoryResponse,
    ReportResponse,
)
from app.modules.reports.service import (
    compute_dashboard_stats,
    create_pending_report,
    delete_owned_report,
    get_owned_report,
    list_user_history,
    serialize_report,
)

verify_reports_router = APIRouter(prefix="/verify", tags=["verify"])
dashboard_router = APIRouter(prefix="/dashboard", tags=["dashboard"])


@verify_reports_router.post(
    "/analyze",
    response_model=AnalyzeResponse,
    status_code=status.HTTP_202_ACCEPTED,
)
def analyze_image(
    payload: AnalyzeRequest,
    request: Request,
    background_tasks: BackgroundTasks,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> AnalyzeResponse:
    rate_limiter.check(
        bucket="verify_analyze",
        key=client_ip(request),
        max_requests=settings.rate_limit_analyze_requests,
        window_seconds=settings.rate_limit_analyze_window_seconds,
    )

    report = create_pending_report(
        db=db,
        user=current_user,
        image_id=str(payload.image_id),
        caption=payload.caption,
        source_url=payload.source_url,
        timezone_name=payload.timezone,
    )

    session_factory = create_session_factory(db.get_bind())
    if os.getenv("VERCEL"):
        # Serverless functions may freeze after returning 202; run within the Fluid Compute window.
        execute_verification_pipeline(
            report_id=report.id,
            session_factory=session_factory,
            settings=settings,
        )
        db.refresh(report)
    else:
        background_tasks.add_task(
            execute_verification_pipeline,
            report_id=report.id,
            session_factory=session_factory,
            settings=settings,
        )
    return AnalyzeResponse(report_id=report.id, status=report.status)


# Declared BEFORE /{report_id} so "history" is never captured as a UUID path param.
@verify_reports_router.get("/history", response_model=HistoryResponse)
def get_history(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=10, ge=1, le=50),
    q: str | None = Query(default=None, max_length=200),
    verdict: str | None = Query(default=None, max_length=32),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> HistoryResponse:
    items, total = list_user_history(
        db,
        user=current_user,
        page=page,
        page_size=page_size,
        q=q,
        verdict=verdict,
    )
    return HistoryResponse(
        items=items,
        total=total,
        page=page,
        page_size=page_size,
    )


@verify_reports_router.get("/{report_id}", response_model=ReportResponse)
def get_report(
    report_id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ReportResponse:
    report = get_owned_report(db, user=current_user, report_id=str(report_id))
    return serialize_report(report)


@verify_reports_router.delete("/{report_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_report(
    report_id: UUID,
    response: Response,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Response:
    delete_owned_report(db, user=current_user, report_id=str(report_id))
    response.status_code = status.HTTP_204_NO_CONTENT
    return response


@dashboard_router.get("/stats", response_model=DashboardStatsResponse)
def get_dashboard_stats(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> DashboardStatsResponse:
    stats = compute_dashboard_stats(db, user=current_user)
    return DashboardStatsResponse(**stats)
