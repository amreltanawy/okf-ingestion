"""Shared pytest fixtures."""

from __future__ import annotations

from pathlib import Path

import pytest

from okf_ingestion.settings import Settings


@pytest.fixture
def fixtures_dir() -> Path:
    """Return tests/fixtures path."""
    return Path(__file__).parent / "fixtures"


@pytest.fixture
def settings(tmp_path: Path) -> Settings:
    """Settings pointed at temporary directories."""
    shared = tmp_path / "shared"
    (shared / "src" / "incoming").mkdir(parents=True)
    (shared / "src" / "processing").mkdir(parents=True)
    (shared / "src" / "done").mkdir(parents=True)
    (shared / "src" / "failed").mkdir(parents=True)
    (shared / "output" / "bundles").mkdir(parents=True)
    (shared / "output" / "manifests").mkdir(parents=True)
    (shared / "output" / "logs").mkdir(parents=True)
    (shared / "state").mkdir(parents=True)
    return Settings(
        src_root=str(shared / "src"),
        src_dir=str(shared / "src" / "incoming"),
        output_dir=str(shared / "output"),
        state_dir=str(shared / "state"),
        chroma_persist_dir=str(shared / "state" / "chromadb"),
        git_repo_path=str(tmp_path / "repo"),
    )
