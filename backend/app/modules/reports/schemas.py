"""Pydantic v2 schemas matching the Part 1 single-source-of-truth Report and Dashboard contract."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any
from uuid import UUID

from pydantic import BaseModel, Field, field_serializer, field_validator


def _iso_utc(value: datetime | None) -> str | None:
    if value is None:
        return None
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


class AnalyzeRequest(BaseModel):
    image_id: UUID
    caption: str = Field(min_length=10, max_length=1000)
    source_url: str | None = Field(default=None, max_length=2048)
    timezone: str = Field(default="UTC", min_length=1, max_length=64)

    @field_validator("caption")
    @classmethod
    def validate_caption_trimmed(cls, value: str) -> str:
        cleaned = value.strip()
        if len(cleaned) < 10:
            raise ValueError("Caption must be at least 10 characters.")
        if len(cleaned) > 1000:
            raise ValueError("Caption must not exceed 1000 characters.")
        return cleaned

    @field_validator("source_url")
    @classmethod
    def normalize_source_url(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        return cleaned or None


class AnalyzeResponse(BaseModel):
    report_id: str
    status: str


class DiscrepancyItem(BaseModel):
    type: str
    severity: str
    detail: str


class EarlierAppearanceItem(BaseModel):
    url: str
    title: str
    date: str | None = None


class VisionReportBlock(BaseModel):
    objects: list[str] = Field(default_factory=list)
    landmarks: list[str] = Field(default_factory=list)
    ocr_text: str = ""
    scene: str = ""
    earlier_appearances: list[EarlierAppearanceItem] = Field(default_factory=list)


class FindingItem(BaseModel):
    status: str
    detail: str


class FindingsBlock(BaseModel):
    visual: FindingItem
    metadata: FindingItem
    temporal: FindingItem
    geographical: FindingItem
    contextual: FindingItem


class MetadataBlock(BaseModel):
    available: bool
    fields: dict[str, Any] = Field(default_factory=dict)


class ClaimItem(BaseModel):
    text: str
    event: str | None = None
    location: str | None = None
    date_text: str | None = None
    resolved_date: str | None = None
    entities: list[str] = Field(default_factory=list)


class EvidenceItem(BaseModel):
    title: str
    url: str
    publisher: str
    published_at: str | None = None
    snippet: str
    relevance: str
    stance: str
    source_tier: str
    content_fetched: bool


class ReportErrorBlock(BaseModel):
    code: str
    message: str


class ReportResponse(BaseModel):
    id: str
    image_id: str
    caption: str
    source_url: str | None
    created_at: datetime
    completed_at: datetime | None
    status: str
    stage: str | None
    verdict: str | None
    confidence: int | None
    discrepancies: list[DiscrepancyItem] = Field(default_factory=list)
    vision: VisionReportBlock
    evidence_strength: str | None
    mode: str
    summary: str
    explanation: str
    findings: FindingsBlock
    metadata: MetadataBlock
    claims: list[ClaimItem] = Field(default_factory=list)
    supporting_evidence: list[EvidenceItem] = Field(default_factory=list)
    contradicting_evidence: list[EvidenceItem] = Field(default_factory=list)
    other_evidence: list[EvidenceItem] = Field(default_factory=list)
    limitations: list[str] = Field(default_factory=list)
    error: ReportErrorBlock | None = None

    @field_serializer("created_at")
    def ser_created(self, value: datetime) -> str:
        return _iso_utc(value) or ""

    @field_serializer("completed_at")
    def ser_completed(self, value: datetime | None) -> str | None:
        return _iso_utc(value)


class HistoryResponse(BaseModel):
    items: list[ReportResponse]
    total: int
    page: int
    page_size: int


class DailyCountItem(BaseModel):
    date: str
    count: int


class DashboardStatsResponse(BaseModel):
    total: int
    by_verdict: dict[str, int]
    failed: int
    recent: list[ReportResponse]
    daily_counts: list[DailyCountItem]
