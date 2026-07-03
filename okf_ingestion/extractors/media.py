"""Audio and video extraction via ffmpeg + OMLX Whisper."""

from __future__ import annotations

import asyncio
import re
import subprocess
import tempfile
import uuid
from pathlib import Path

from okf_ingestion.extractors.base import ExtractorBase
from okf_ingestion.models import ExtractedArtifact, Modality, SourceRef


class MediaExtractor(ExtractorBase):
    """Transcribe audio and video sources."""

    modality = Modality.AUDIO

    async def extract(self, path: Path, source_ref: SourceRef) -> list[ExtractedArtifact]:
        """Extract audio and transcribe with Whisper on OMLX."""
        if self.client is None:
            msg = "MediaExtractor requires an OMLX client"
            raise RuntimeError(msg)

        suffix = path.suffix.lower()
        audio_path = path
        if suffix in {".mp4", ".mov", ".mkv", ".webm", ".avi"}:
            source_ref = source_ref.model_copy(update={"modality": Modality.VIDEO})
            with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tmp:
                audio_path = Path(tmp.name)
            await asyncio.to_thread(
                subprocess.run,
                [
                    "ffmpeg",
                    "-y",
                    "-i",
                    str(path),
                    "-vn",
                    "-acodec",
                    "pcm_s16le",
                    "-ar",
                    "16000",
                    "-ac",
                    "1",
                    str(audio_path),
                ],
                check=True,
                capture_output=True,
            )

        transcript = await self.client.transcribe(audio_path)
        if audio_path != path:
            audio_path.unlink(missing_ok=True)

        segments = self._segment_transcript(transcript)
        artifacts: list[ExtractedArtifact] = []
        for index, (start, end, text) in enumerate(segments, start=1):
            artifacts.append(
                ExtractedArtifact(
                    artifact_id=uuid.uuid4().hex[:12],
                    source_ref=source_ref,
                    title=f"Segment {index}",
                    text=text,
                    section=f"segment-{index}",
                    start_time=start,
                    end_time=end,
                    metadata={"segment_index": index},
                )
            )
        return artifacts

    def _segment_transcript(self, transcript: str) -> list[tuple[float | None, float | None, str]]:
        """Split transcript into paragraph segments."""
        paragraphs = [p.strip() for p in re.split(r"\n\s*\n", transcript) if p.strip()]
        if not paragraphs:
            return [(None, None, transcript.strip())]
        return [(None, None, paragraph) for paragraph in paragraphs]
