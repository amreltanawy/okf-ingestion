"""Pydantic models for the OKF ingestion intermediate schema."""

from __future__ import annotations

from datetime import datetime
from enum import StrEnum
from typing import Any

from pydantic import BaseModel, Field


class Modality(StrEnum):
    """Source file modality."""

    WEBSITE = "website"
    VIDEO = "video"
    AUDIO = "audio"
    PDF = "pdf"
    IMAGE = "image"
    TEXT = "text"


class ReviewStatus(StrEnum):
    """Concept review lifecycle."""

    DRAFTED = "drafted"
    REVIEWED = "reviewed"
    APPROVED = "approved"
    REJECTED = "rejected"


class SourceRef(BaseModel):
    """Provenance reference for extracted or enriched content."""

    path: str
    checksum: str
    modality: Modality
    mime_type: str | None = None
    captured_at: datetime = Field(default_factory=datetime.utcnow)


class SourceDocument(BaseModel):
    """A claimed source file ready for processing."""

    job_id: str
    path: str
    filename: str
    checksum: str
    modality: Modality
    mime_type: str | None = None
    size_bytes: int
    claimed_at: datetime = Field(default_factory=datetime.utcnow)


class ExtractedArtifact(BaseModel):
    """Structured content extracted from a source."""

    artifact_id: str
    source_ref: SourceRef
    title: str | None = None
    text: str
    section: str | None = None
    page_ref: int | None = None
    start_time: float | None = None
    end_time: float | None = None
    links: list[str] = Field(default_factory=list)
    metadata: dict[str, Any] = Field(default_factory=dict)
    confidence: float = 1.0


class Chunk(BaseModel):
    """Text chunk passed to the enricher."""

    chunk_id: str
    source_ref: SourceRef
    text: str
    heading: str | None = None
    artifact_id: str
    metadata: dict[str, Any] = Field(default_factory=dict)


class LinkCandidate(BaseModel):
    """Suggested cross-link between concepts."""

    from_slug: str
    to_slug: str
    similarity: float
    reason: str | None = None


class ConceptCandidate(BaseModel):
    """Enriched OKF concept before rendering."""

    slug: str
    type: str
    title: str
    description: str
    body: str
    tags: list[str] = Field(default_factory=list)
    resource: str | None = None
    timestamp: datetime = Field(default_factory=datetime.utcnow)
    source_ref: SourceRef
    review_status: ReviewStatus = ReviewStatus.DRAFTED
    confidence: float = 0.8
    links: list[LinkCandidate] = Field(default_factory=list)
    extension_fields: dict[str, Any] = Field(default_factory=dict)


class OKFBundle(BaseModel):
    """Rendered OKF bundle metadata."""

    job_id: str
    modality: Modality
    source_checksum: str
    concepts: list[ConceptCandidate]
    index_path: str = "index.md"
    log_path: str = "log.md"
    created_at: datetime = Field(default_factory=datetime.utcnow)


class ValidationIssue(BaseModel):
    """Single validation finding."""

    severity: str
    file: str
    message: str
    rule: str


class ValidationResult(BaseModel):
    """OKF bundle validation outcome."""

    job_id: str
    passed: bool
    errors: list[ValidationIssue] = Field(default_factory=list)
    warnings: list[ValidationIssue] = Field(default_factory=list)


class JobManifest(BaseModel):
    """Per-job processing manifest written to output/manifests/."""

    job_id: str
    status: str
    source_path: str
    source_checksum: str
    modality: Modality
    bundle_path: str | None = None
    git_branch: str | None = None
    validation: ValidationResult | None = None
    error: str | None = None
    started_at: datetime
    finished_at: datetime | None = None
    log_path: str | None = None
