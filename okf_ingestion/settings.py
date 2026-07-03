"""Application settings from environment variables."""

from __future__ import annotations

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Pipeline configuration."""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    omlx_endpoint: str = "http://host.docker.internal:8000/v1"
    omlx_api_key: str = "omlx"
    llm_model: str = "gemma-4-26b-a4b-it-4bit"
    embedding_model: str = "Qwen3-Embedding-4B-4bit-DWQ"
    embedding_model_fallback: str = "Qwen3-Embedding-0.6B-4bit-DWQ"
    asr_model: str = "whisper-large-v3-turbo"
    ocr_model: str = "Unlimited-OCR-MLX"
    ocr_model_fallback: str = "unlimited-ocr-mxfp8-mlx"

    src_root: str = "/shared/src"
    src_dir: str = "/shared/src/incoming"
    output_dir: str = "/shared/output"
    state_dir: str = "/shared/state"

    poll_interval_seconds: int = 10
    debounce_seconds: int = 3
    stability_checks: int = 2
    max_retries: int = 3

    git_repo_path: str = "/repo"
    git_branch_prefix: str = "ingest"
    auto_pr: bool = False

    redis_url: str = "redis://redis:6379/0"
    chroma_persist_dir: str = "/shared/state/chromadb"

    @property
    def processing_dir(self) -> str:
        """Path for in-flight source files."""
        return f"{self.src_root}/processing"

    @property
    def done_dir(self) -> str:
        """Path for successfully processed sources."""
        return f"{self.src_root}/done"

    @property
    def failed_dir(self) -> str:
        """Path for failed sources."""
        return f"{self.src_root}/failed"

    @property
    def bundles_dir(self) -> str:
        """Path for OKF bundle output."""
        return f"{self.output_dir}/bundles"

    @property
    def manifests_dir(self) -> str:
        """Path for job manifests."""
        return f"{self.output_dir}/manifests"

    @property
    def logs_dir(self) -> str:
        """Path for per-job logs."""
        return f"{self.output_dir}/logs"


def get_settings() -> Settings:
    """Return cached settings instance."""
    return Settings()
