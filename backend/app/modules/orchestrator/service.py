"""Pipeline orchestrator running metadata -> claims -> visual -> evidence -> verdict."""

from __future__ import annotations

import logging
from typing import Any

from sqlalchemy.orm import Session, sessionmaker

from app.core.config import Settings
from app.db.base import utc_now
from app.db.models import (
    AnalysisHistory,
    EvidenceSource,
    ExtractedClaim,
    MetadataRecord,
    UploadedImage,
    VerificationReport,
)
from app.modules.claims.service import extract_claims
from app.modules.evidence.service import collect_and_classify_evidence
from app.modules.evidence.url_safety import UnsafeURLError, validate_safe_url
from app.modules.exif.service import MISSING_EXIF_NOTE
from app.modules.image_processing.service import resolve_stored_image_path
from app.modules.verification.config import load_scoring_weights
from app.modules.verification.engine import evaluate_verification
from app.providers.errors import ProviderError
from app.providers.interfaces import (
    LLMProvider,
    ReverseImageProvider,
    SearchProvider,
    VisionProvider,
)
from app.providers.llm import build_llm_provider
from app.providers.reverse_image import (
    REVERSE_IMAGE_UNAVAILABLE_LIMITATION,
    build_reverse_image_provider,
)
from app.providers.search import build_search_provider
from app.providers.vision import build_vision_provider

logger = logging.getLogger(__name__)


def _log_event(
    db: Session, report_id: str, stage: str | None, event: str, detail: str = ""
) -> None:
    db.add(
        AnalysisHistory(
            report_id=report_id,
            stage=stage,
            event=event,
            detail=detail[:1000],
        )
    )
    db.commit()


def _set_stage(db: Session, report: VerificationReport, stage: str) -> None:
    report.status = "PROCESSING"
    report.stage = stage
    db.commit()
    _log_event(db, report.id, stage, "stage_started", f"Entered stage: {stage}")


def execute_verification_pipeline(
    *,
    report_id: str,
    session_factory: sessionmaker[Session],
    settings: Settings,
    llm_provider: LLMProvider | None = None,
    vision_provider: VisionProvider | None = None,
    search_provider: SearchProvider | None = None,
    reverse_image_provider: ReverseImageProvider | None = None,
    use_configured_providers: bool = True,
) -> None:
    """Execute the full verification pipeline using its own DB session."""
    db = session_factory()
    try:
        report = db.get(VerificationReport, report_id)
        if report is None:
            return
        image = db.get(UploadedImage, report.image_id)
        if image is None:
            report.status = "FAILED"
            report.error_code = "IMAGE_MISSING"
            report.error_message = "Associated uploaded image could not be found."
            report.completed_at = utc_now()
            db.commit()
            return

        active_llm = (
            llm_provider
            if llm_provider is not None
            else (build_llm_provider(settings) if use_configured_providers else None)
        )
        active_vision = (
            vision_provider
            if vision_provider is not None
            else (build_vision_provider(settings) if use_configured_providers else None)
        )
        active_search = (
            search_provider
            if search_provider is not None
            else (build_search_provider(settings) if use_configured_providers else None)
        )
        active_reverse = (
            reverse_image_provider
            if reverse_image_provider is not None
            else (
                build_reverse_image_provider(settings)
                if use_configured_providers
                else None
            )
        )

        # LIVE mode requires both LLM and search providers.
        mode = "LIVE" if (active_llm is not None and active_search is not None) else "DEVELOPMENT"
        report.mode = mode
        limitations: list[str] = []

        if active_llm is None:
            limitations.append(
                "LLM provider is not configured (set LLM_API_KEY in backend/.env)."
            )
        if active_search is None:
            limitations.append(
                "Search provider is not configured (set SEARCH_API_KEY or SEARCH_PROVIDER=duckduckgo)."
            )

        # Stage 1: Metadata (read from stored original EXIF snapshot)
        _set_stage(db, report, "metadata")
        exif_data: dict[str, Any] = dict(image.exif_json or {})
        metadata_payload = {
            "available": bool(exif_data.get("available", False)),
            "fields": dict(exif_data.get("fields") or {}),
            "geolocation": exif_data.get("geolocation"),
            "software_hint": exif_data.get("software_hint"),
            "note": str(exif_data.get("note") or MISSING_EXIF_NOTE),
        }
        db.add(
            MetadataRecord(
                report_id=report.id,
                available=metadata_payload["available"],
                fields_json=metadata_payload["fields"],
            )
        )
        db.commit()

        # Check optional source_url safety note
        source_url_note: str | None = None
        if report.source_url:
            try:
                validate_safe_url(report.source_url)
            except UnsafeURLError:
                source_url_note = (
                    "Submitted source URL was blocked by SSRF safety validation and not fetched."
                )

        # Stage 2: Claims extraction
        _set_stage(db, report, "claims")
        claims, claim_limitations = extract_claims(
            caption=report.caption,
            submitted_at=report.created_at,
            tz_name=report.timezone,
            llm_provider=active_llm,
        )
        for lim in claim_limitations:
            if lim not in limitations:
                limitations.append(lim)

        for claim in claims:
            db.add(
                ExtractedClaim(
                    report_id=report.id,
                    text=claim["text"],
                    event=claim.get("event"),
                    location=claim.get("location"),
                    date_text=claim.get("date_text"),
                    resolved_date=claim.get("resolved_date"),
                    entities_json=list(claim.get("entities") or []),
                )
            )
        db.commit()

        # Stage 3: Visual analysis & optional reverse image search
        _set_stage(db, report, "visual")
        stored_vision = dict(image.vision_json or {})
        vision_result: dict[str, Any] = {
            "available": False,
            "objects": [],
            "landmarks": [],
            "ocr_text": "",
            "scene": "",
            "earlier_appearances": [],
        }

        if stored_vision.get("available"):
            vision_result.update(
                {
                    "available": True,
                    "objects": list(stored_vision.get("objects") or []),
                    "landmarks": list(stored_vision.get("landmarks") or []),
                    "ocr_text": str(stored_vision.get("ocr_text") or ""),
                    "scene": str(stored_vision.get("scene") or ""),
                    "earlier_appearances": list(
                        stored_vision.get("earlier_appearances") or []
                    ),
                }
            )
        elif active_vision is not None:
            image_bytes: bytes | None = (
                bytes(image.image_bytes) if image.image_bytes is not None else None
            )
            if image_bytes is None:
                file_path = resolve_stored_image_path(settings.upload_path, image.storage_key)
                if file_path.is_file():
                    image_bytes = file_path.read_bytes()
            if image_bytes is not None:
                try:
                    obs = active_vision.analyze_image(
                        image_bytes=image_bytes, mime_type=image.content_type
                    )
                    vision_result.update(
                        {
                            "available": True,
                            "objects": list(obs.get("objects") or []),
                            "landmarks": list(obs.get("landmarks") or []),
                            "ocr_text": str(obs.get("ocr_text") or ""),
                            "scene": str(obs.get("scene") or ""),
                        }
                    )
                except ProviderError as exc:
                    limitations.append(
                        f"Visual analysis failed ({exc.provider}: {exc.message})."
                    )
                if active_reverse is not None:
                    try:
                        vision_result["earlier_appearances"] = (
                            active_reverse.find_earlier_appearances(
                                image_bytes=image_bytes, mime_type=image.content_type
                            )
                        )
                    except ProviderError:
                        limitations.append(
                            "Reverse image search failed; earlier appearances were not checked."
                        )
                else:
                    limitations.append(REVERSE_IMAGE_UNAVAILABLE_LIMITATION)
        else:
            limitations.append(REVERSE_IMAGE_UNAVAILABLE_LIMITATION)

        report.vision_json = vision_result
        db.commit()

        # Stage 4: Evidence collection & quote-verified stance
        _set_stage(db, report, "evidence")
        evidence_items, ev_limitations = collect_and_classify_evidence(
            caption=report.caption,
            claims=claims,
            source_tiers_path=settings.source_tiers_config_path,
            landmarks=vision_result.get("landmarks"),
            search_provider=active_search,
            llm_provider=active_llm,
        )
        for lim in ev_limitations:
            if lim not in limitations:
                limitations.append(lim)

        for item in evidence_items:
            db.add(
                EvidenceSource(
                    report_id=report.id,
                    bucket=item["bucket"],
                    title=item["title"],
                    url=item["url"],
                    publisher=item["publisher"],
                    published_at=item.get("published_at"),
                    snippet=item["snippet"],
                    relevance=item["relevance"],
                    stance=item["stance"],
                    source_tier=item["source_tier"],
                    content_fetched=bool(item["content_fetched"]),
                    quoted_passage=item.get("quoted_passage"),
                )
            )
        db.commit()

        # Stage 5: Deterministic verdict & preliminary confidence scoring
        _set_stage(db, report, "verdict")
        weights = load_scoring_weights(settings.scoring_config_path)
        decision = evaluate_verification(
            mode=mode,
            metadata=metadata_payload,
            claims=claims,
            vision=vision_result,
            evidence=evidence_items,
            weights=weights,
            source_url_note=source_url_note,
        )

        report.verdict = decision["verdict"]
        report.confidence = decision["confidence"]
        report.evidence_strength = decision["evidence_strength"]
        report.discrepancies_json = decision["discrepancies"]
        report.findings_json = decision["findings"]
        report.summary = decision["summary"]
        report.explanation = decision["explanation"]
        report.limitations_json = limitations
        report.status = "COMPLETED"
        report.completed_at = utc_now()
        db.commit()
        _log_event(db, report.id, "verdict", "completed", f"Verdict: {report.verdict}")
    except Exception:
        logger.exception("Verification pipeline failed for report %s", report_id)
        db.rollback()
        report = db.get(VerificationReport, report_id)
        if report is not None:
            report.status = "FAILED"
            report.verdict = None
            report.confidence = None
            report.error_code = "PIPELINE_ERROR"
            report.error_message = (
                "An unexpected error occurred during analysis. Please try again."
            )
            report.completed_at = utc_now()
            db.commit()
    finally:
        db.close()
