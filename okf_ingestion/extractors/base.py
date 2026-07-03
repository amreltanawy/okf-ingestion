"""Base extractor interface."""

from __future__ import annotations

from abc import ABC, abstractmethod
from pathlib import Path

from okf_ingestion.llm.client import OMLXClient
from okf_ingestion.models import ExtractedArtifact, Modality, SourceRef


class ExtractorBase(ABC):
    """Abstract extractor for a single modality."""

    modality: Modality

    def __init__(self, client: OMLXClient | None = None) -> None:
        """Store optional OMLX client for model-backed extraction."""
        self.client = client

    @abstractmethod
    async def extract(self, path: Path, source_ref: SourceRef) -> list[ExtractedArtifact]:
        """Extract structured artifacts from a source file."""
