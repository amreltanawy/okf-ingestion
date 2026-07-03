"""Image extraction via OMLX OCR and captioning."""

from __future__ import annotations

import base64
import uuid
from pathlib import Path

from okf_ingestion.extractors.base import ExtractorBase
from okf_ingestion.models import ExtractedArtifact, Modality, SourceRef


class ImageExtractor(ExtractorBase):
    """OCR and caption images when they carry durable knowledge."""

    modality = Modality.IMAGE

    async def extract(self, path: Path, source_ref: SourceRef) -> list[ExtractedArtifact]:
        """Run OCR and optional caption generation."""
        if self.client is None:
            msg = "ImageExtractor requires an OMLX client"
            raise RuntimeError(msg)

        ocr_text = await self.client.ocr_image(path)
        data = base64.b64encode(path.read_bytes()).decode("ascii")
        suffix = path.suffix.lower().lstrip(".")
        mime = "image/png" if suffix == "png" else f"image/{suffix or 'jpeg'}"
        caption = await self.client.chat(
            [
                {
                    "role": "user",
                    "content": [
                        {
                            "type": "text",
                            "text": (
                                "Describe this image for a knowledge base. "
                                "Focus on durable facts, diagrams, and relationships."
                            ),
                        },
                        {
                            "type": "image_url",
                            "image_url": {"url": f"data:{mime};base64,{data}"},
                        },
                    ],
                }
            ],
            max_tokens=2048,
        )

        combined = "\n\n".join(part for part in [ocr_text.strip(), caption.strip()] if part)
        if len(combined) < 40:
            return []

        return [
            ExtractedArtifact(
                artifact_id=uuid.uuid4().hex[:12],
                source_ref=source_ref,
                title=path.stem,
                text=combined,
                section="image",
                metadata={"ocr_chars": len(ocr_text), "caption_chars": len(caption)},
                confidence=0.75,
            )
        ]
