"""LLM enrichment into OKF concept candidates."""

from __future__ import annotations

import json
import re
import uuid
from datetime import datetime

from okf_ingestion.llm.client import OMLXClient
from okf_ingestion.models import Chunk, ConceptCandidate, ExtractedArtifact, ReviewStatus


def artifacts_to_chunks(artifacts: list[ExtractedArtifact]) -> list[Chunk]:
    """Convert extracted artifacts into enricher chunks."""
    chunks: list[Chunk] = []
    for artifact in artifacts:
        chunks.append(
            Chunk(
                chunk_id=uuid.uuid4().hex[:12],
                source_ref=artifact.source_ref,
                text=artifact.text,
                heading=artifact.title,
                artifact_id=artifact.artifact_id,
                metadata=artifact.metadata,
            )
        )
    return chunks


def _slugify(value: str) -> str:
    """Create a filesystem-safe slug."""
    slug = re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-")
    return slug or "concept"


class Enricher:
    """Generate OKF concept candidates from chunks."""

    def __init__(self, client: OMLXClient) -> None:
        """Store OMLX client."""
        self.client = client

    async def enrich_chunk(self, chunk: Chunk, modality: str) -> ConceptCandidate:
        """Enrich a single chunk into a concept candidate."""
        prompt = f"""
You are generating an OKF v0.1 concept from extracted source content.
Return strict JSON with keys: type, title, description, tags, body.
Modality: {modality}
Heading: {chunk.heading or "none"}

Content:
{chunk.text[:12000]}
"""
        raw = await self.client.chat(
            [{"role": "user", "content": prompt}],
            temperature=0.1,
            max_tokens=4096,
        )
        payload = self._parse_json(raw)
        title = str(payload.get("title") or chunk.heading or "Untitled concept")
        concept_type = str(payload.get("type") or f"{modality}/section")
        description = str(payload.get("description") or title)
        tags_raw = payload.get("tags", [])
        tags = [str(tag) for tag in tags_raw] if isinstance(tags_raw, list) else []
        body = str(payload.get("body") or chunk.text)
        slug = f"{modality}/{_slugify(title)}"

        return ConceptCandidate(
            slug=slug,
            type=concept_type,
            title=title,
            description=description,
            body=body,
            tags=tags,
            resource=chunk.source_ref.path,
            timestamp=datetime.utcnow(),
            source_ref=chunk.source_ref,
            review_status=ReviewStatus.DRAFTED,
            confidence=0.8,
            extension_fields={"artifact_id": chunk.artifact_id},
        )

    async def enrich(
        self,
        artifacts: list[ExtractedArtifact],
        modality: str,
    ) -> list[ConceptCandidate]:
        """Enrich all artifacts for a job."""
        concepts: list[ConceptCandidate] = []
        for chunk in artifacts_to_chunks(artifacts):
            concepts.append(await self.enrich_chunk(chunk, modality))
        return concepts

    def _parse_json(self, raw: str) -> dict[str, object]:
        """Parse JSON from model output, tolerating fenced blocks."""
        cleaned = raw.strip()
        if "```" in cleaned:
            cleaned = cleaned.split("```", 2)[1]
            if cleaned.startswith("json"):
                cleaned = cleaned[4:]
        start = cleaned.find("{")
        end = cleaned.rfind("}")
        if start >= 0 and end > start:
            cleaned = cleaned[start : end + 1]
        parsed: object = json.loads(cleaned)
        if not isinstance(parsed, dict):
            return {}
        return {str(key): value for key, value in parsed.items()}
