"""OMLX client tests with mocked OpenAI API."""

from pathlib import Path

import httpx
import pytest
import respx

from okf_ingestion.llm.client import OMLXClient
from okf_ingestion.settings import Settings


@pytest.mark.asyncio
@respx.mock
async def test_chat_and_embed(tmp_path: Path) -> None:
    """Client uses OpenAI-compatible endpoints."""
    settings = Settings(omlx_endpoint="http://testserver/v1", omlx_api_key="omlx")
    client = OMLXClient(settings)

    content_json = (
        '{"title":"T","type":"text/x","description":"d","tags":[],"body":"b"}'
    )
    respx.post("http://testserver/v1/chat/completions").mock(
        return_value=httpx.Response(
            200,
            json={
                "choices": [{"message": {"content": content_json}}],
                "usage": {"prompt_tokens": 1, "completion_tokens": 2, "total_tokens": 3},
            },
        )
    )
    respx.post("http://testserver/v1/embeddings").mock(
        return_value=httpx.Response(
            200,
            json={"data": [{"embedding": [0.1, 0.2, 0.3]}], "usage": {"total_tokens": 1}},
        )
    )

    text = await client.chat([{"role": "user", "content": "hi"}])
    assert "title" in text
    vector = await client.embed("hello")
    assert len(vector) == 3
