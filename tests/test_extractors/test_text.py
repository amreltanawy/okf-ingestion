"""Text extractor tests."""

from pathlib import Path

import pytest

from okf_ingestion.extractors.text import TextExtractor
from okf_ingestion.models import Modality, SourceRef


@pytest.mark.asyncio
async def test_text_extractor_headings(fixtures_dir: Path) -> None:
    """Markdown headings become sections."""
    path = fixtures_dir / "sample.txt"
    ref = SourceRef(path=str(path), checksum="1", modality=Modality.TEXT)
    artifacts = await TextExtractor().extract(path, ref)
    titles = [a.title for a in artifacts]
    assert "Introduction" in titles
    assert "Details" in titles
