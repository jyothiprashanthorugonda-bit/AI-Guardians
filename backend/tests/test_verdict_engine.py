"""Unit tests for deterministic verdict rules, discrepancies, severity, and confidence."""

from __future__ import annotations

from app.modules.verification.config import ScoringWeights
from app.modules.verification.engine import (
    EVENT_VS_IMAGE_NOTE,
    count_independent_reliable,
    evaluate_verification,
)

WEIGHTS = ScoringWeights()


def _src(
    *,
    publisher: str,
    stance: str,
    tier: str = "TRUSTED_NEWS",
    fetched: bool = True,
    title: str = "Unique report headline",
    snippet: str = "Distinct reporting details.",
    mismatch: bool = False,
):
    return {
        "title": f"{title} from {publisher}",
        "url": f"https://{publisher}/story",
        "publisher": publisher,
        "snippet": f"{snippet} ({publisher})",
        "stance": stance,
        "source_tier": tier,
        "content_fetched": fetched,
        "image_context_mismatch": mismatch,
        "mismatch_detail": "Photo is from a 2019 event." if mismatch else "",
    }


def test_verdict_misleading_on_reliable_context_mismatch() -> None:
    result = evaluate_verification(
        mode="LIVE",
        metadata={"available": False, "fields": {}},
        claims=[{"text": "Protest yesterday", "resolved_date": "2026-12-21", "location": "Paris"}],
        vision={"available": True, "scene": "Crowd", "earlier_appearances": []},
        evidence=[_src(publisher="reuters.com", stance="CONTRADICTS", mismatch=True)],
        weights=WEIGHTS,
    )
    assert result["verdict"] == "MISLEADING"
    assert result["confidence"] == 50
    assert any(d["type"] == "CONTEXTUAL" and d["severity"] == "HIGH" for d in result["discrepancies"])
    assert EVENT_VS_IMAGE_NOTE in result["explanation"]


def test_verdict_insufficient_on_conflicting_reliable_sources() -> None:
    result = evaluate_verification(
        mode="LIVE",
        metadata={"available": False, "fields": {}},
        claims=[{"text": "Event claim"}],
        vision={"available": False},
        evidence=[
            _src(publisher="reuters.com", stance="SUPPORTS"),
            _src(publisher="bbc.com", stance="CONTRADICTS"),
        ],
        weights=WEIGHTS,
    )
    assert result["verdict"] == "INSUFFICIENT_EVIDENCE"
    assert result["confidence"] is None
    assert "conflict" in result["summary"].lower()


def test_verdict_false_on_two_independent_reliable_contradictions() -> None:
    result = evaluate_verification(
        mode="LIVE",
        metadata={"available": False, "fields": {}},
        claims=[{"text": "False claim"}],
        vision={"available": False},
        evidence=[
            _src(publisher="reuters.com", stance="CONTRADICTS", title="Alpha dispatch", snippet="Independent alpha text"),
            _src(publisher="gov.uk", stance="CONTRADICTS", tier="OFFICIAL", title="Beta advisory", snippet="Independent beta text"),
        ],
        weights=WEIGHTS,
    )
    assert result["verdict"] == "FALSE"
    assert result["confidence"] == 60  # 50 + 10 for 2nd independent source
    assert result["evidence_strength"] == "MODERATE"


def test_verdict_true_requires_image_tied_to_event() -> None:
    meta_match = {
        "available": True,
        "fields": {"datetime_original": "2026:12:21 10:00:00"},
        "geolocation": {"matched": True, "city": "London", "country": "United Kingdom"},
    }
    evidence = [
        _src(publisher="reuters.com", stance="SUPPORTS", title="Alpha", snippet="Completely distinct alpha story"),
        _src(publisher="bbc.com", stance="SUPPORTS", title="Beta", snippet="Unrelated wording beta article"),
        _src(publisher="nasa.gov", stance="SUPPORTS", tier="OFFICIAL", title="Gamma", snippet="Separate official release gamma"),
    ]
    tied = evaluate_verification(
        mode="LIVE",
        metadata=meta_match,
        claims=[{"text": "London flood", "resolved_date": "2026-12-21", "location": "London"}],
        vision={"available": True, "scene": "Flooded street"},
        evidence=evidence,
        weights=WEIGHTS,
    )
    assert tied["verdict"] == "TRUE"
    assert tied["confidence"] == 80  # 50 + 20 (3 sources) + 10 (image tied)

    # Without image tie -> INSUFFICIENT_EVIDENCE even with 3 supporting sources.
    untied = evaluate_verification(
        mode="LIVE",
        metadata={"available": False, "fields": {}},
        claims=[{"text": "London flood", "resolved_date": "2026-12-21", "location": "London"}],
        vision={"available": False},
        evidence=evidence,
        weights=WEIGHTS,
    )
    assert untied["verdict"] == "INSUFFICIENT_EVIDENCE"
    assert untied["confidence"] is None


def test_snippet_only_and_exif_mismatch_alone_cannot_decide_verdict() -> None:
    res = evaluate_verification(
        mode="LIVE",
        metadata={
            "available": True,
            "fields": {"datetime_original": "2020:01:01 12:00:00", "software": "Photoshop"},
            "geolocation": {"matched": True, "city": "Berlin", "country": "Germany"},
            "software_hint": "Editing software recorded (Photoshop).",
        },
        claims=[{"text": "Paris storm", "resolved_date": "2026-12-21", "location": "Paris"}],
        vision={"available": False},
        evidence=[
            _src(publisher="reuters.com", stance="CONTRADICTS", fetched=False),
            _src(publisher="bbc.com", stance="CONTRADICTS", fetched=False),
        ],
        weights=WEIGHTS,
    )
    assert res["verdict"] == "INSUFFICIENT_EVIDENCE"
    assert res["confidence"] is None
    types = {(d["type"], d["severity"]) for d in res["discrepancies"]}
    assert ("TEMPORAL", "MEDIUM") in types
    assert ("GEOSPATIAL", "MEDIUM") in types
    assert ("SOURCE", "LOW") in types


def test_wire_story_dedup_prevents_double_counting() -> None:
    items = [
        {
            "publisher": "reuters.com",
            "title": "Bridge closed after storm floods downtown area",
            "snippet": "Officials closed the main downtown bridge after severe storm flooding overnight.",
            "source_tier": "TRUSTED_NEWS",
            "content_fetched": True,
        },
        {
            "publisher": "apnews.com",
            "title": "Bridge closed after storm floods downtown area",
            "snippet": "Officials closed the main downtown bridge after severe storm flooding overnight.",
            "source_tier": "TRUSTED_NEWS",
            "content_fetched": True,
        },
    ]
    unique = count_independent_reliable(items)
    assert len(unique) == 1


def test_development_mode_returns_null_confidence() -> None:
    res = evaluate_verification(
        mode="DEVELOPMENT",
        metadata={"available": False, "fields": {}},
        claims=[{"text": "Any claim"}],
        vision={"available": False},
        evidence=[],
        weights=WEIGHTS,
    )
    assert res["verdict"] == "INSUFFICIENT_EVIDENCE"
    assert res["confidence"] is None
