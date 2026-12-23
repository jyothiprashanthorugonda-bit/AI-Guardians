"""Persistence queries and serialization for reports, history, and dashboard stats."""

from __future__ import annotations

from collections import Counter
from datetime import datetime, timedelta, timezone
from typing import Any

from fastapi import status
from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.core.errors import AppError
from app.db.models import UploadedImage, User, VerificationReport
from app.modules.evidence.url_safety import UnsafeURLError, validate_safe_url
from app.modules.reports.schemas import ReportResponse

_UNKNOWN_FINDING = {"status": "UNKNOWN", "detail": "Not evaluated yet."}
_VERDICT_KEYS = ("TRUE", "MISLEADING", "FALSE", "INSUFFICIENT_EVIDENCE")


def create_pending_report(
    *,
    db: Session,
    user: User,
    image_id: str,
    caption: str,
    source_url: str | None,
    timezone_name: str,
) -> VerificationReport:
    image = db.scalar(
        select(UploadedImage).where(
            UploadedImage.id == image_id,
            UploadedImage.user_id == user.id,
        )
    )
    if image is None:
        raise AppError(
            code="NOT_FOUND",
            message="Image not found.",
            status_code=status.HTTP_404_NOT_FOUND,
        )

    safe_source_url: str | None = None
    if source_url:
        try:
            safe_source_url = validate_safe_url(source_url)
        except UnsafeURLError as exc:
            raise AppError(
                code="UNSAFE_SOURCE_URL",
                message=str(exc),
                status_code=status.HTTP_400_BAD_REQUEST,
            ) from None

    report = VerificationReport(
        user_id=user.id,
        image_id=image.id,
        caption=caption,
        source_url=safe_source_url,
        timezone=timezone_name or "UTC",
        status="PENDING",
        stage=None,
        verdict=None,
        confidence=None,
        evidence_strength=None,
        mode="DEVELOPMENT",
        summary="",
        explanation="",
        vision_json={},
        findings_json={},
        discrepancies_json=[],
        limitations_json=[],
    )
    db.add(report)
    db.commit()
    db.refresh(report)
    return report


def _load_report_query():
    return select(VerificationReport).options(
        selectinload(VerificationReport.metadata_record),
        selectinload(VerificationReport.claims),
        selectinload(VerificationReport.evidence_sources),
    )


def get_owned_report(
    db: Session, *, user: User, report_id: str
) -> VerificationReport:
    report = db.scalar(
        _load_report_query().where(
            VerificationReport.id == report_id,
            VerificationReport.user_id == user.id,
        )
    )
    if report is None:
        raise AppError(
            code="NOT_FOUND",
            message="Report not found.",
            status_code=status.HTTP_404_NOT_FOUND,
        )
    return report


def delete_owned_report(db: Session, *, user: User, report_id: str) -> None:
    report = db.scalar(
        select(VerificationReport).where(
            VerificationReport.id == report_id,
            VerificationReport.user_id == user.id,
        )
    )
    if report is None:
        raise AppError(
            code="NOT_FOUND",
            message="Report not found.",
            status_code=status.HTTP_404_NOT_FOUND,
        )
    db.delete(report)
    db.commit()


def serialize_report(report: VerificationReport) -> ReportResponse:
    vision_raw = dict(report.vision_json or {})
    findings_raw = dict(report.findings_json or {})

    findings = {
        key: findings_raw.get(key) or _UNKNOWN_FINDING
        for key in ("visual", "metadata", "temporal", "geographical", "contextual")
    }

    metadata_payload = (
        {
            "available": bool(report.metadata_record.available),
            "fields": dict(report.metadata_record.fields_json or {}),
        }
        if report.metadata_record is not None
        else {"available": False, "fields": {}}
    )

    claims_payload = [
        {
            "text": c.text,
            "event": c.event,
            "location": c.location,
            "date_text": c.date_text,
            "resolved_date": c.resolved_date,
            "entities": list(c.entities_json or []),
        }
        for c in report.claims
    ]

    supporting: list[dict[str, Any]] = []
    contradicting: list[dict[str, Any]] = []
    other: list[dict[str, Any]] = []

    for ev in report.evidence_sources:
        item = {
            "title": ev.title,
            "url": ev.url,
            "publisher": ev.publisher,
            "published_at": ev.published_at,
            "snippet": ev.snippet,
            "relevance": ev.relevance,
            "stance": ev.stance,
            "source_tier": ev.source_tier,
            "content_fetched": bool(ev.content_fetched),
        }
        if ev.bucket == "supporting":
            supporting.append(item)
        elif ev.bucket == "contradicting":
            contradicting.append(item)
        else:
            other.append(item)

    err_block = (
        {"code": report.error_code or "FAILED", "message": report.error_message or "Analysis failed."}
        if report.status == "FAILED"
        else None
    )

    return ReportResponse(
        id=report.id,
        image_id=report.image_id,
        caption=report.caption,
        source_url=report.source_url,
        created_at=report.created_at,
        completed_at=report.completed_at,
        status=report.status,
        stage=report.stage,
        verdict=report.verdict,
        confidence=report.confidence,
        discrepancies=list(report.discrepancies_json or []),
        vision={
            "objects": list(vision_raw.get("objects") or []),
            "landmarks": list(vision_raw.get("landmarks") or []),
            "ocr_text": str(vision_raw.get("ocr_text") or ""),
            "scene": str(vision_raw.get("scene") or ""),
            "earlier_appearances": list(vision_raw.get("earlier_appearances") or []),
        },
        evidence_strength=report.evidence_strength,
        mode=report.mode,
        summary=report.summary or "",
        explanation=report.explanation or "",
        findings=findings,
        metadata=metadata_payload,
        claims=claims_payload,
        supporting_evidence=supporting,
        contradicting_evidence=contradicting,
        other_evidence=other,
        limitations=list(report.limitations_json or []),
        error=err_block,
    )


def list_user_history(
    db: Session,
    *,
    user: User,
    page: int,
    page_size: int,
    q: str | None,
    verdict: str | None,
) -> tuple[list[ReportResponse], int]:
    filters = [VerificationReport.user_id == user.id]
    if q and q.strip():
        escaped = q.strip().replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        filters.append(VerificationReport.caption.ilike(f"%{escaped}%", escape="\\"))
    if verdict and verdict.strip():
        normalized = verdict.strip().upper()
        if normalized == "FAILED":
            filters.append(VerificationReport.status == "FAILED")
        elif normalized in _VERDICT_KEYS:
            filters.append(VerificationReport.verdict == normalized)

    total = int(
        db.scalar(select(func.count(VerificationReport.id)).where(*filters)) or 0
    )

    offset = (page - 1) * page_size
    rows = list(
        db.scalars(
            _load_report_query()
            .where(*filters)
            .order_by(VerificationReport.created_at.desc())
            .offset(offset)
            .limit(page_size)
        ).all()
    )
    return [serialize_report(r) for r in rows], total


def compute_dashboard_stats(db: Session, *, user: User) -> dict[str, Any]:
    rows = list(
        db.scalars(
            _load_report_query()
            .where(VerificationReport.user_id == user.id)
            .order_by(VerificationReport.created_at.desc())
        ).all()
    )

    by_verdict = {k: 0 for k in _VERDICT_KEYS}
    failed = 0
    day_counts: Counter[str] = Counter()

    today = datetime.now(timezone.utc).date()
    for row in rows:
        if row.status == "FAILED":
            failed += 1
        elif row.verdict in by_verdict:
            by_verdict[row.verdict] += 1
        created = row.created_at
        if created.tzinfo is None:
            created = created.replace(tzinfo=timezone.utc)
        day_str = created.astimezone(timezone.utc).date().isoformat()
        day_counts[day_str] += 1

    # Always provide a clean 14-day continuous series for charts.
    daily_counts = []
    for offset in range(13, -1, -1):
        d = (today - timedelta(days=offset)).isoformat()
        daily_counts.append({"date": d, "count": day_counts.get(d, 0)})

    recent = [serialize_report(r) for r in rows[:5]]
    return {
        "total": len(rows),
        "by_verdict": by_verdict,
        "failed": failed,
        "recent": recent,
        "daily_counts": daily_counts,
    }
