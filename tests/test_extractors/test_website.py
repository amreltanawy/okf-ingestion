"""Website extractor tests."""

from pathlib import Path

import pytest

from okf_ingestion.extractors.website import WebsiteExtractor
from okf_ingestion.models import Modality, SourceRef


@pytest.mark.asyncio
async def test_website_extractor_sections(fixtures_dir: Path) -> None:
    """HTML sample yields titled sections."""
    path = fixtures_dir / "sample.html"
    ref = SourceRef(path=str(path), checksum="1", modality=Modality.WEBSITE)
    artifacts = await WebsiteExtractor().extract(path, ref)
    assert artifacts
    assert any("Pricing" in (a.title or "") or "pricing" in a.text.lower() for a in artifacts)
    assert any("/tables/orders.md" in link for a in artifacts for link in a.links)
