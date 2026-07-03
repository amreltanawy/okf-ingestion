"""Plain text and markdown extraction."""

from __future__ import annotations

import json
import re
import uuid
from pathlib import Path

import yaml

from okf_ingestion.extractors.base import ExtractorBase
from okf_ingestion.models import ExtractedArtifact, Modality, SourceRef

HEADING_RE = re.compile(r"^(#{1,6})\s+(.+)$")


class TextExtractor(ExtractorBase):
    """Normalize and section plain text sources."""

    modality = Modality.TEXT

    async def extract(self, path: Path, source_ref: SourceRef) -> list[ExtractedArtifact]:
        """Split text files into logical sections."""
        suffix = path.suffix.lower()
        raw = path.read_text(encoding="utf-8", errors="ignore")

        if suffix == ".json":
            payload = json.loads(raw)
            raw = yaml.safe_dump(payload, sort_keys=False)
        elif suffix in {".yaml", ".yml"}:
            payload = yaml.safe_load(raw)
            raw = yaml.safe_dump(payload, sort_keys=False)

        sections: list[tuple[str | None, str]] = []
        heading: str | None = None
        buffer: list[str] = []
        for line in raw.splitlines():
            match = HEADING_RE.match(line)
            if match:
                if buffer:
                    sections.append((heading, "\n".join(buffer).strip()))
                    buffer = []
                heading = match.group(2).strip()
            elif line.strip():
                buffer.append(line)
            elif buffer:
                sections.append((heading, "\n".join(buffer).strip()))
                buffer = []
                heading = None
        if buffer:
            sections.append((heading, "\n".join(buffer).strip()))

        if not sections:
            paragraphs = [p.strip() for p in re.split(r"\n\s*\n", raw) if p.strip()]
            sections = [(None, paragraph) for paragraph in paragraphs] or [(None, raw)]

        artifacts: list[ExtractedArtifact] = []
        for section_heading, text in sections:
            if not text.strip():
                continue
            artifacts.append(
                ExtractedArtifact(
                    artifact_id=uuid.uuid4().hex[:12],
                    source_ref=source_ref,
                    title=section_heading or path.stem,
                    text=text,
                    section=section_heading,
                )
            )
        return artifacts
