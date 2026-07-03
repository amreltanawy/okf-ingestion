"""OpenAI-compatible OMLX client wrapper."""

from __future__ import annotations

import base64
import logging
from pathlib import Path
from typing import Any

from openai import AsyncOpenAI
from openai.types.chat import ChatCompletionMessageParam
from tenacity import retry, stop_after_attempt, wait_exponential

from okf_ingestion.settings import Settings

logger = logging.getLogger(__name__)


class OMLXClient:
    """Thin async client over the OpenAI SDK pointed at OMLX."""

    def __init__(self, settings: Settings) -> None:
        """Initialize client from settings."""
        self.settings = settings
        self._client = AsyncOpenAI(
            base_url=settings.omlx_endpoint,
            api_key=settings.omlx_api_key,
        )
        self.total_tokens = 0

    def _track_usage(self, usage: Any) -> None:
        """Log token usage from a completion response."""
        if usage is None:
            return
        total = getattr(usage, "total_tokens", 0) or 0
        self.total_tokens += int(total)
        logger.info(
            "OMLX tokens prompt=%s completion=%s total=%s session_total=%s",
            getattr(usage, "prompt_tokens", 0),
            getattr(usage, "completion_tokens", 0),
            total,
            self.total_tokens,
        )

    @retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=2, max=30))
    async def chat(
        self,
        messages: list[ChatCompletionMessageParam],
        *,
        model: str | None = None,
        temperature: float = 0.2,
        max_tokens: int = 4096,
    ) -> str:
        """Run a chat completion and return assistant text."""
        response = await self._client.chat.completions.create(
            model=model or self.settings.llm_model,
            messages=messages,
            temperature=temperature,
            max_tokens=max_tokens,
            timeout=120.0,
        )
        self._track_usage(response.usage)
        content = response.choices[0].message.content
        return content or ""

    @retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=2, max=30))
    async def embed(self, text: str, *, model: str | None = None) -> list[float]:
        """Generate an embedding vector for text."""
        try:
            response = await self._client.embeddings.create(
                model=model or self.settings.embedding_model,
                input=text,
                timeout=60.0,
            )
        except Exception:
            response = await self._client.embeddings.create(
                model=self.settings.embedding_model_fallback,
                input=text,
                timeout=60.0,
            )
        self._track_usage(response.usage)
        return list(response.data[0].embedding)

    @retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=2, max=30))
    async def transcribe(self, audio_path: Path, *, model: str | None = None) -> str:
        """Transcribe audio via OpenAI-compatible transcription endpoint."""
        with audio_path.open("rb") as audio_file:
            response = await self._client.audio.transcriptions.create(
                model=model or self.settings.asr_model,
                file=audio_file,
                timeout=300.0,
            )
        return str(response.text if hasattr(response, "text") else response)

    @retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=2, max=30))
    async def ocr_image(
        self,
        image_path: Path,
        *,
        model: str | None = None,
        prompt: str = "Extract all visible text from this image. Return plain text only.",
    ) -> str:
        """OCR an image via vision chat completion."""
        data = base64.b64encode(image_path.read_bytes()).decode("ascii")
        suffix = image_path.suffix.lower().lstrip(".")
        mime = "image/png" if suffix == "png" else f"image/{suffix or 'jpeg'}"
        messages: list[ChatCompletionMessageParam] = [
            {
                "role": "user",
                "content": [
                    {"type": "text", "text": prompt},
                    {
                        "type": "image_url",
                        "image_url": {"url": f"data:{mime};base64,{data}"},
                    },
                ],
            }
        ]
        try:
            return await self.chat(
                messages,
                model=model or self.settings.ocr_model,
                max_tokens=8192,
            )
        except Exception:
            return await self.chat(
                messages,
                model=self.settings.ocr_model_fallback,
                max_tokens=8192,
            )
