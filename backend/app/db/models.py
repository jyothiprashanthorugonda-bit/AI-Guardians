"""SQLAlchemy 2.0 ORM models for VeritasAI (portable across SQLite and PostgreSQL)."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    LargeBinary,
    String,
    Text,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, generate_uuid, utc_now


class User(Base):
    __tablename__ = "users"

    id: Mapped[str] = mapped_column(
        Uuid(as_uuid=False), primary_key=True, default=generate_uuid
    )
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    email: Mapped[str] = mapped_column(String(255), nullable=False, unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    token_version: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now
    )

    uploaded_images: Mapped[list[UploadedImage]] = relationship(
        back_populates="user", cascade="all, delete-orphan"
    )
    reports: Mapped[list[VerificationReport]] = relationship(
        back_populates="user", cascade="all, delete-orphan"
    )


class UploadedImage(Base):
    __tablename__ = "uploaded_images"

    id: Mapped[str] = mapped_column(
        Uuid(as_uuid=False), primary_key=True, default=generate_uuid
    )
    user_id: Mapped[str] = mapped_column(
        Uuid(as_uuid=False),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    storage_key: Mapped[str] = mapped_column(String(255), nullable=False, unique=True)
    original_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    content_type: Mapped[str] = mapped_column(String(64), nullable=False)
    format: Mapped[str] = mapped_column(String(16), nullable=False)
    width: Mapped[int] = mapped_column(Integer, nullable=False)
    height: Mapped[int] = mapped_column(Integer, nullable=False)
    size_bytes: Mapped[int] = mapped_column(Integer, nullable=False)
    exif_json: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    vision_json: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    image_bytes: Mapped[bytes | None] = mapped_column(LargeBinary, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now
    )

    user: Mapped[User] = relationship(back_populates="uploaded_images")
    reports: Mapped[list[VerificationReport]] = relationship(
        back_populates="image", cascade="all, delete-orphan"
    )


class VerificationReport(Base):
    __tablename__ = "verification_reports"
    __table_args__ = (
        Index("ix_reports_user_created", "user_id", "created_at"),
        Index("ix_reports_status", "status"),
    )

    id: Mapped[str] = mapped_column(
        Uuid(as_uuid=False), primary_key=True, default=generate_uuid
    )
    user_id: Mapped[str] = mapped_column(
        Uuid(as_uuid=False),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    image_id: Mapped[str] = mapped_column(
        Uuid(as_uuid=False),
        ForeignKey("uploaded_images.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    caption: Mapped[str] = mapped_column(Text, nullable=False)
    source_url: Mapped[str | None] = mapped_column(String(2048), nullable=True)
    timezone: Mapped[str] = mapped_column(String(64), nullable=False, default="UTC")

    status: Mapped[str] = mapped_column(String(24), nullable=False, default="PENDING")
    stage: Mapped[str | None] = mapped_column(String(24), nullable=True)
    verdict: Mapped[str | None] = mapped_column(String(32), nullable=True)
    confidence: Mapped[int | None] = mapped_column(Integer, nullable=True)
    evidence_strength: Mapped[str | None] = mapped_column(String(16), nullable=True)
    mode: Mapped[str] = mapped_column(String(16), nullable=False, default="DEVELOPMENT")

    summary: Mapped[str] = mapped_column(Text, nullable=False, default="")
    explanation: Mapped[str] = mapped_column(Text, nullable=False, default="")

    vision_json: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    findings_json: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    discrepancies_json: Mapped[list[dict[str, Any]]] = mapped_column(
        JSON, nullable=False, default=list
    )
    limitations_json: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)

    error_code: Mapped[str | None] = mapped_column(String(64), nullable=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now
    )
    completed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    user: Mapped[User] = relationship(back_populates="reports")
    image: Mapped[UploadedImage] = relationship(back_populates="reports")
    metadata_record: Mapped[MetadataRecord | None] = relationship(
        back_populates="report", cascade="all, delete-orphan", uselist=False
    )
    claims: Mapped[list[ExtractedClaim]] = relationship(
        back_populates="report", cascade="all, delete-orphan"
    )
    evidence_sources: Mapped[list[EvidenceSource]] = relationship(
        back_populates="report", cascade="all, delete-orphan"
    )
    history_events: Mapped[list[AnalysisHistory]] = relationship(
        back_populates="report", cascade="all, delete-orphan"
    )


class MetadataRecord(Base):
    __tablename__ = "metadata_records"

    id: Mapped[str] = mapped_column(
        Uuid(as_uuid=False), primary_key=True, default=generate_uuid
    )
    report_id: Mapped[str] = mapped_column(
        Uuid(as_uuid=False),
        ForeignKey("verification_reports.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
        index=True,
    )
    available: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    fields_json: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now
    )

    report: Mapped[VerificationReport] = relationship(back_populates="metadata_record")


class ExtractedClaim(Base):
    __tablename__ = "extracted_claims"

    id: Mapped[str] = mapped_column(
        Uuid(as_uuid=False), primary_key=True, default=generate_uuid
    )
    report_id: Mapped[str] = mapped_column(
        Uuid(as_uuid=False),
        ForeignKey("verification_reports.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    text: Mapped[str] = mapped_column(Text, nullable=False)
    event: Mapped[str | None] = mapped_column(Text, nullable=True)
    location: Mapped[str | None] = mapped_column(String(255), nullable=True)
    date_text: Mapped[str | None] = mapped_column(String(255), nullable=True)
    resolved_date: Mapped[str | None] = mapped_column(String(64), nullable=True)
    entities_json: Mapped[list[dict[str, Any]]] = mapped_column(
        JSON, nullable=False, default=list
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now
    )

    report: Mapped[VerificationReport] = relationship(back_populates="claims")


class EvidenceSource(Base):
    __tablename__ = "evidence_sources"

    id: Mapped[str] = mapped_column(
        Uuid(as_uuid=False), primary_key=True, default=generate_uuid
    )
    report_id: Mapped[str] = mapped_column(
        Uuid(as_uuid=False),
        ForeignKey("verification_reports.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    bucket: Mapped[str] = mapped_column(String(32), nullable=False, default="other")
    title: Mapped[str] = mapped_column(String(512), nullable=False)
    url: Mapped[str] = mapped_column(String(2048), nullable=False)
    publisher: Mapped[str] = mapped_column(String(255), nullable=False, default="")
    published_at: Mapped[str | None] = mapped_column(String(64), nullable=True)
    snippet: Mapped[str] = mapped_column(Text, nullable=False, default="")
    relevance: Mapped[str] = mapped_column(String(32), nullable=False, default="MEDIUM")
    stance: Mapped[str] = mapped_column(String(24), nullable=False, default="NEUTRAL")
    source_tier: Mapped[str] = mapped_column(String(24), nullable=False, default="OTHER")
    content_fetched: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    quoted_passage: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now
    )

    report: Mapped[VerificationReport] = relationship(back_populates="evidence_sources")


class AnalysisHistory(Base):
    __tablename__ = "analysis_history"

    id: Mapped[str] = mapped_column(
        Uuid(as_uuid=False), primary_key=True, default=generate_uuid
    )
    report_id: Mapped[str] = mapped_column(
        Uuid(as_uuid=False),
        ForeignKey("verification_reports.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    stage: Mapped[str | None] = mapped_column(String(24), nullable=True)
    event: Mapped[str] = mapped_column(String(64), nullable=False)
    detail: Mapped[str] = mapped_column(Text, nullable=False, default="")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now
    )

    report: Mapped[VerificationReport] = relationship(back_populates="history_events")
