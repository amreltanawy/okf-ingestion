"""Website and HTML extraction."""

from __future__ import annotations

import re
import uuid
from pathlib import Path
from urllib.parse import urljoin, urlparse

import trafilatura
from bs4 import BeautifulSoup

from okf_ingestion.extractors.base import ExtractorBase
from okf_ingestion.models import ExtractedArtifact, Modality, SourceRef

URL_PATTERN = re.compile(r"^https?://", re.IGNORECASE)


def _resolve_url(path: Path) -> str | None:
    """Read URL from shortcut or HTML file metadata."""
    if path.suffix.lower() == ".url":
        for line in path.read_text(encoding="utf-8", errors="ignore").splitlines():
            if line.lower().startswith("url="):
                return line.split("=", 1)[1].strip()
    if path.suffix.lower() in {".txt"}:
        first = path.read_text(encoding="utf-8", errors="ignore").strip().splitlines()[0]
        if URL_PATTERN.match(first):
            return first
    return None


class WebsiteExtractor(ExtractorBase):
    """Extract content from HTML files or URL shortcuts."""

    modality = Modality.WEBSITE

    async def extract(self, path: Path, source_ref: SourceRef) -> list[ExtractedArtifact]:
        """Parse local HTML or fetch remote URL content."""
        url = _resolve_url(path)
        if url:
            downloaded = trafilatura.fetch_url(url)
            html = downloaded or ""
            canonical = url
        else:
            html = path.read_text(encoding="utf-8", errors="ignore")
            canonical = f"file://{path.name}"

        metadata = trafilatura.extract_metadata(html)
        title = metadata.title if metadata and metadata.title else path.stem
        body = trafilatura.extract(html, include_links=True, include_tables=True) or ""
        soup = BeautifulSoup(html, "html.parser")
        links: list[str] = []
        for anchor in soup.find_all("a", href=True):
            href = str(anchor.get("href", ""))
            if not href:
                continue
            joined = urljoin(canonical, href)
            if urlparse(joined).scheme in {"http", "https", "file"}:
                links.append(joined)
        links = sorted(set(links))

        sections: list[tuple[str | None, str]] = []
        current_heading: str | None = None
        buffer: list[str] = []
        for line in body.splitlines():
            if line.startswith("#"):
                if buffer:
                    sections.append((current_heading, "\n".join(buffer).strip()))
                    buffer = []
                current_heading = line.lstrip("# ").strip()
            elif line.strip():
                buffer.append(line)
        if buffer:
            sections.append((current_heading, "\n".join(buffer).strip()))

        if not sections:
            sections = [(None, body)]

        artifacts: list[ExtractedArtifact] = []
        for heading, text in sections:
            if not text.strip():
                continue
            artifacts.append(
                ExtractedArtifact(
                    artifact_id=uuid.uuid4().hex[:12],
                    source_ref=source_ref,
                    title=heading or title,
                    text=text,
                    section=heading,
                    links=links,
                    metadata={"canonical_url": canonical},
                )
            )
        return artifacts
