"""Pydantic v2 schemas for upload, image serving, metadata, and vision inspection."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field


class UploadResponse(BaseModel):
    image_id: str
    width: int
    height: int
    format: str
    size_bytes: int


class GeolocationResult(BaseModel):
    matched: bool
    city: str | None = None
    country: str | None = None
    distance_km: float | None = None
    label: str
    source: str = "offline_gazetteer"


class MetadataInspection(BaseModel):
    available: bool
    status: str
    fields: dict[str, Any] = Field(default_factory=dict)
    geolocation: GeolocationResult | None = None
    software_hint: str | None = None
    note: str


class EarlierAppearance(BaseModel):
    url: str
    title: str
    date: str | None = None


class VisionInspection(BaseModel):
    available: bool
    mode: str
    provider: str | None = None
    objects: list[str] = Field(default_factory=list)
    landmarks: list[str] = Field(default_factory=list)
    ocr_text: str = ""
    scene: str = ""
    manipulation_hints: list[str] = Field(default_factory=list)
    earlier_appearances: list[EarlierAppearance] = Field(default_factory=list)
    observation_note: str


class ImageInspectionResponse(BaseModel):
    image_id: str
    width: int
    height: int
    format: str
    size_bytes: int
    metadata: MetadataInspection
    vision: VisionInspection
    limitations: list[str] = Field(default_factory=list)
