"""Deterministic discrepancy detection, severity assignment, verdict rules, and scoring.

The LLM NEVER chooses the verdict or confidence number.
"""

from __future__ import annotations

import re
from typing import Any
from urllib.parse import urlparse

from app.modules.verification.config import ScoringWeights

RELIABLE_TIERS = frozenset({"OFFICIAL", "TRUSTED_NEWS"})
EVENT_VS_IMAGE_NOTE = (
    "Proof that an event happened is not proof that this photo shows it."
)
_WIRE_PREFIXES = ("reuters", "apnews", "associated press", "afp")


def _extract_year(date_str: str | None) -> int | None:
    if not date_str:
        return None
    match = re.search(r"(19\d{2}|20\d{2})", str(date_str))
    return int(match.group(1)) if match else None


def _normalize_publisher(item: dict[str, Any]) -> str:
    pub = str(item.get("publisher") or "").strip().lower().removeprefix("www.")
    if pub:
        return pub
    try:
        return (urlparse(str(item.get("url") or "")).hostname or "").lower().removeprefix(
            "www."
        )
    except Exception:
        return ""


def _tokenize_title(text: str) -> set[str]:
    return {t for t in re.findall(r"[a-z0-9]{3,}", text.lower()) if t not in {"the", "and", "for", "with"}}


def _looks_like_same_wire_story(a: dict[str, Any], b: dict[str, Any]) -> bool:
    """Heuristic wire-story deduplication to avoid double-counting syndicated copies."""
    tokens_a = _tokenize_title(f"{a.get('title', '')} {a.get('snippet', '')}")
    tokens_b = _tokenize_title(f"{b.get('title', '')} {b.get('snippet', '')}")
    if not tokens_a or not tokens_b:
        return False
    overlap = len(tokens_a & tokens_b) / min(len(tokens_a), len(tokens_b))
    if overlap >= 0.78:
        return True
    pub_a = _normalize_publisher(a)
    pub_b = _normalize_publisher(b)
    if (
        any(w in pub_a for w in _WIRE_PREFIXES)
        and any(w in pub_b for w in _WIRE_PREFIXES)
        and overlap >= 0.55
    ):
        return True
    return False


def is_reliable_evidence(item: dict[str, Any]) -> bool:
    return (
        item.get("source_tier") in RELIABLE_TIERS
        and bool(item.get("content_fetched"))
    )


def count_independent_reliable(items: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Return representative independent reliable sources (distinct publishers, non-wire dupes)."""
    unique: list[dict[str, Any]] = []
    seen_publishers: set[str] = set()
    for item in items:
        if not is_reliable_evidence(item):
            continue
        pub = _normalize_publisher(item)
        if pub and pub in seen_publishers:
            continue
        if any(_looks_like_same_wire_story(item, existing) for existing in unique):
            continue
        if pub:
            seen_publishers.add(pub)
        unique.append(item)
    return unique


def _location_matches(claimed_loc: str, candidate_loc: str) -> bool:
    a = claimed_loc.strip().lower()
    b = candidate_loc.strip().lower()
    if not a or not b:
        return True
    if a in b or b in a:
        return True
    tokens_a = _tokenize_title(a)
    tokens_b = _tokenize_title(b)
    return bool(tokens_a & tokens_b)


def compute_preliminary_confidence(
    *,
    verdict: str,
    mode: str,
    supporting_count: int,
    image_tied: bool,
    discrepancies: list[dict[str, Any]],
    weights: ScoringWeights,
) -> int | None:
    """Calculate the preliminary, uncalibrated score (0–95 clamped), or None."""
    if mode != "LIVE" or verdict not in ("TRUE", "FALSE", "MISLEADING"):
        return None

    score = weights.base_score
    extra_sources = max(0, supporting_count - 1)
    source_bonus = min(
        extra_sources * weights.per_extra_independent_reliable_source,
        weights.max_source_bonus,
    )
    score += source_bonus

    if image_tied:
        score += weights.image_tied_bonus

    # Subtract penalty for each MEDIUM/HIGH discrepancy arguing against the verdict.
    for disc in discrepancies:
        sev = disc.get("severity")
        if sev not in ("MEDIUM", "HIGH"):
            continue
        dtype = disc.get("type")
        if verdict == "TRUE":
            score -= weights.discrepancy_penalty_medium_or_high
        elif verdict == "FALSE" and dtype in ("TEMPORAL", "GEOSPATIAL"):
            score -= weights.discrepancy_penalty_medium_or_high
        elif verdict == "MISLEADING" and dtype == "SOURCE":
            score -= weights.discrepancy_penalty_medium_or_high

    return max(weights.min_score, min(weights.max_score, int(score)))


def evaluate_verification(
    *,
    mode: str,
    metadata: dict[str, Any],
    claims: list[dict[str, Any]],
    vision: dict[str, Any],
    evidence: list[dict[str, Any]],
    weights: ScoringWeights,
    source_url_note: str | None = None,
) -> dict[str, Any]:
    """Deterministically compute discrepancies, findings, evidence strength, verdict, and score."""
    primary_claim = claims[0] if claims else {}
    claimed_date = primary_claim.get("resolved_date") or primary_claim.get("date_text")
    claimed_year = _extract_year(claimed_date)
    claimed_location = str(primary_claim.get("location") or "").strip()

    exif_available = bool(metadata.get("available"))
    exif_fields = dict(metadata.get("fields") or {})
    exif_date = exif_fields.get("datetime_original") or exif_fields.get("datetime")
    exif_year = _extract_year(exif_date)
    geo = metadata.get("geolocation") or {}
    geo_city = str(geo.get("city") or "").strip()
    geo_country = str(geo.get("country") or "").strip()
    geo_label = " ".join(part for part in (geo_city, geo_country) if part)

    discrepancies: list[dict[str, Any]] = []

    # 1. Metadata / software hint (LOW)
    software_hint = metadata.get("software_hint")
    if software_hint:
        discrepancies.append(
            {
                "type": "SOURCE",
                "severity": "LOW",
                "detail": str(software_hint),
            }
        )
    if source_url_note:
        discrepancies.append(
            {
                "type": "SOURCE",
                "severity": "LOW",
                "detail": source_url_note,
            }
        )

    # 2. Temporal comparison: EXIF date vs claimed date (MEDIUM — never alone decides verdict)
    exif_time_consistent = False
    temporal_status = "UNKNOWN"
    temporal_detail = "Insufficient date information to compare image and caption."
    if exif_year and claimed_year:
        if abs(exif_year - claimed_year) >= 1:
            temporal_status = "INCONSISTENT"
            temporal_detail = (
                f"EXIF capture year ({exif_year}) differs from the claimed date ({claimed_date})."
            )
            discrepancies.append(
                {
                    "type": "TEMPORAL",
                    "severity": "MEDIUM",
                    "detail": temporal_detail,
                }
            )
        else:
            exif_time_consistent = True
            temporal_status = "CONSISTENT"
            temporal_detail = (
                f"EXIF capture year ({exif_year}) aligns with the claimed date ({claimed_date})."
            )

    # Earlier appearance date check (from reverse image search)
    earlier_appearances = list(vision.get("earlier_appearances") or [])
    confirmed_earlier_mismatch = False
    reliable_earlier_match = False
    for appearance in earlier_appearances:
        app_date = appearance.get("date")
        app_year = _extract_year(app_date)
        app_url = str(appearance.get("url") or "")
        if app_year and claimed_year and app_year < claimed_year:
            confirmed_earlier_mismatch = True
            temporal_status = "INCONSISTENT"
            temporal_detail = (
                f"Earlier appearance dated {app_date} precedes claimed date ({claimed_date})."
            )
            discrepancies.append(
                {
                    "type": "TEMPORAL",
                    "severity": "HIGH",
                    "detail": f"Dated earlier appearance ({app_date}) found at {app_url} before claimed date.",
                }
            )
            break
        if app_date and app_year == claimed_year:
            reliable_earlier_match = True

    # 3. Geospatial comparison: offline EXIF GPS / landmark vs claimed location (MEDIUM)
    exif_place_consistent = False
    geo_status = "UNKNOWN"
    geo_detail = "No verifiable location metadata to compare against the caption."
    if claimed_location and geo.get("matched") and geo_label:
        if not _location_matches(claimed_location, geo_label):
            geo_status = "INCONSISTENT"
            geo_detail = (
                f"Offline EXIF GPS resolves near {geo_label}, which differs from claimed location '{claimed_location}'."
            )
            discrepancies.append(
                {
                    "type": "GEOSPATIAL",
                    "severity": "MEDIUM",
                    "detail": geo_detail,
                }
            )
        else:
            exif_place_consistent = True
            geo_status = "CONSISTENT"
            geo_detail = (
                f"Offline EXIF GPS resolves near {geo_label}, consistent with '{claimed_location}'."
            )
    elif claimed_location and vision.get("landmarks"):
        landmark_text = ", ".join(str(x) for x in vision["landmarks"][:3])
        geo_detail = (
            f"Recognized landmark observation(s): {landmark_text}. Claimed location: '{claimed_location}'."
        )

    # 4. Reliable evidence analysis
    reliable_supporting = count_independent_reliable(
        [e for e in evidence if e.get("stance") == "SUPPORTS"]
    )
    reliable_contradicting = count_independent_reliable(
        [e for e in evidence if e.get("stance") == "CONTRADICTS"]
    )
    context_mismatch_sources = [
        e
        for e in evidence
        if is_reliable_evidence(e) and bool(e.get("image_context_mismatch"))
    ]

    contextual_status = "UNKNOWN"
    contextual_detail = "No reliable page confirmed whether this specific image matches the event."
    if context_mismatch_sources:
        contextual_status = "INCONSISTENT"
        detail = (
            str(context_mismatch_sources[0].get("mismatch_detail") or "").strip()
            or "Reliable source indicates this image is from a different time, place, or context."
        )
        contextual_detail = detail
        discrepancies.append(
            {
                "type": "CONTEXTUAL",
                "severity": "HIGH",
                "detail": detail,
            }
        )
    elif reliable_earlier_match:
        contextual_status = "CONSISTENT"
        contextual_detail = "An earlier appearance date matches the claimed event period."

    visual_status = "UNKNOWN"
    if vision.get("available"):
        visual_status = (
            "INCONSISTENT"
            if context_mismatch_sources or confirmed_earlier_mismatch
            else "CONSISTENT"
            if reliable_earlier_match
            else "UNKNOWN"
        )
        visual_detail = (
            str(vision.get("scene") or "Visual observations recorded (not forensic proof).")
        )
    else:
        visual_detail = "Vision analysis was unavailable or not configured."

    metadata_status = "UNKNOWN" if not exif_available else "CONSISTENT"
    if exif_available and (temporal_status == "INCONSISTENT" or geo_status == "INCONSISTENT"):
        metadata_status = "INCONSISTENT"
    metadata_detail = str(
        metadata.get("note")
        or "No metadata available. This alone says nothing about authenticity."
    )

    findings = {
        "visual": {"status": visual_status, "detail": visual_detail},
        "metadata": {"status": metadata_status, "detail": metadata_detail},
        "temporal": {"status": temporal_status, "detail": temporal_detail},
        "geographical": {"status": geo_status, "detail": geo_detail},
        "contextual": {"status": contextual_status, "detail": contextual_detail},
    }

    any_image_inconsistent = any(
        findings[k]["status"] == "INCONSISTENT"
        for k in ("visual", "temporal", "geographical", "contextual")
    )
    image_tied = reliable_earlier_match or (exif_time_consistent and exif_place_consistent)

    # Evidence strength indicator
    total_indep_reliable = len(reliable_supporting) + len(reliable_contradicting)
    if total_indep_reliable == 0:
        evidence_strength = "NONE" if not evidence else "WEAK"
    elif total_indep_reliable == 1:
        evidence_strength = "WEAK"
    elif total_indep_reliable == 2:
        evidence_strength = "MODERATE"
    else:
        evidence_strength = "STRONG"

    # Deterministic verdict rules (exact order from specification)
    if mode != "LIVE":
        verdict = "INSUFFICIENT_EVIDENCE"
        verdict_source_count = 0
        summary = "Development mode: analysis could not run against live AI and search providers."
        explanation = (
            "No real verification was performed because required provider keys are missing. "
            f"{EVENT_VS_IMAGE_NOTE}"
        )
    elif context_mismatch_sources or confirmed_earlier_mismatch:
        verdict = "MISLEADING"
        verdict_source_count = len(context_mismatch_sources) or 1
        summary = "Reliable evidence or an earlier dated appearance indicates this image is misrepresented."
        explanation = (
            "At least one reliable fetched source or confirmed earlier appearance indicates "
            "the image comes from a different time, place, or context than claimed. "
            f"{EVENT_VS_IMAGE_NOTE}"
        )
    elif len(reliable_supporting) >= 1 and len(reliable_contradicting) >= 1:
        verdict = "INSUFFICIENT_EVIDENCE"
        verdict_source_count = 0
        summary = "Reliable sources conflict on this claim."
        explanation = (
            f"Found {len(reliable_supporting)} reliable supporting source(s) and "
            f"{len(reliable_contradicting)} reliable contradicting source(s). "
            "Because credible evidence points in both directions, no decisive verdict can be assigned. "
            f"{EVENT_VS_IMAGE_NOTE}"
        )
    elif len(reliable_contradicting) >= 2:
        verdict = "FALSE"
        verdict_source_count = len(reliable_contradicting)
        summary = (
            f"{len(reliable_contradicting)} independent reliable sources contradict the central claim."
        )
        explanation = (
            "Multiple independent OFFICIAL or TRUSTED_NEWS sources with fetched content "
            "and verified quotes contradict the claim. "
            f"{EVENT_VS_IMAGE_NOTE}"
        )
    elif len(reliable_supporting) >= 2 and not any_image_inconsistent and image_tied:
        verdict = "TRUE"
        verdict_source_count = len(reliable_supporting)
        summary = (
            f"{len(reliable_supporting)} independent reliable sources support the claim and image checks align."
        )
        explanation = (
            "Multiple independent reliable sources support the central claim, no image checks "
            "are inconsistent, and the image itself is tied to the event via matching appearance "
            f"or consistent EXIF time and place. {EVENT_VS_IMAGE_NOTE}"
        )
    else:
        verdict = "INSUFFICIENT_EVIDENCE"
        verdict_source_count = 0
        if len(reliable_supporting) >= 2 and not image_tied:
            summary = "Claim is supported by reliable sources, but this specific image is not tied to the event."
        elif len(reliable_supporting) == 1 or len(reliable_contradicting) == 1:
            summary = "Only one independent reliable source was found; two are required for a decisive verdict."
        else:
            summary = "Insufficient reliable fetched evidence to verify or refute this claim."
        explanation = (
            f"{summary} Snippets alone and EXIF mismatches alone never decide a verdict. "
            f"{EVENT_VS_IMAGE_NOTE}"
        )

    confidence = compute_preliminary_confidence(
        verdict=verdict,
        mode=mode,
        supporting_count=verdict_source_count,
        image_tied=image_tied,
        discrepancies=discrepancies,
        weights=weights,
    )

    return {
        "verdict": verdict,
        "confidence": confidence,
        "evidence_strength": evidence_strength,
        "discrepancies": discrepancies,
        "findings": findings,
        "summary": summary,
        "explanation": explanation,
    }
