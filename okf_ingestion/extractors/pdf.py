"""PDF extraction with scanned-page OCR routing."""

from __future__ import annotations

import tempfile
import uuid
from pathlib import Path

import fitz  # type: ignore[import-untyped]

from okf_ingestion.extractors.base import ExtractorBase
from okf_ingestion.models import ExtractedArtifact, Modality, SourceRef


class PDFExtractor(ExtractorBase):
    """Extract text and sections from PDF files."""

    modality = Modality.PDF

    async def extract(self, path: Path, source_ref: SourceRef) -> list[ExtractedArtifact]:
        """Extract text by page; OCR scanned pages via OMLX."""
        doc = fitz.open(path)
        artifacts: list[ExtractedArtifact] = []
        current_heading: str | None = None
        buffer: list[str] = []

        def flush(page_num: int) -> None:
            nonlocal buffer, current_heading
            if not buffer:
                return
            text = "\n".join(buffer).strip()
            if text:
                artifacts.append(
                    ExtractedArtifact(
                        artifact_id=uuid.uuid4().hex[:12],
                        source_ref=source_ref,
                        title=current_heading or f"Page {page_num}",
                        text=text,
                        section=current_heading,
                        page_ref=page_num,
                    )
                )
            buffer = []

        for page_index in range(len(doc)):
            page = doc[page_index]
            text = page.get_text("text").strip()
            page_num = page_index + 1
            if len(text) < 40 and self.client is not None:
                with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as tmp:
                    pix = page.get_pixmap()
                    pix.save(tmp.name)
                    ocr_path = Path(tmp.name)
                try:
                    text = await self.client.ocr_image(
                        ocr_path,
                        prompt="Extract all text from this document page.",
                    )
                finally:
                    ocr_path.unlink(missing_ok=True)

            for line in text.splitlines():
                stripped = line.strip()
                if not stripped:
                    continue
                if len(stripped) < 80 and stripped.isupper():
                    flush(page_num)
                    current_heading = stripped.title()
                    continue
                buffer.append(stripped)
            flush(page_num)

        doc.close()
        return artifacts
