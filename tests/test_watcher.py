"""Watcher tests."""

import asyncio
from pathlib import Path

import pytest

from okf_ingestion.settings import Settings
from okf_ingestion.state import JobState
from okf_ingestion.watcher import FileWatcher, file_checksum, should_ignore


def test_should_ignore_patterns() -> None:
    """Ignored files are filtered."""
    assert should_ignore(Path(".DS_Store"))
    assert should_ignore(Path("file.tmp"))
    assert should_ignore(Path("~$doc.docx"))
    assert not should_ignore(Path("report.pdf"))


def test_file_checksum(tmp_path: Path) -> None:
    """Checksum is stable."""
    path = tmp_path / "a.txt"
    path.write_text("hello", encoding="utf-8")
    assert file_checksum(path) == file_checksum(path)


@pytest.mark.asyncio
async def test_dedup_skips_duplicate(settings: Settings, tmp_path: Path) -> None:
    """Duplicate checksum is not dispatched twice."""
    db = str(tmp_path / "jobs.db")
    state = JobState(db)
    seen: list[str] = []

    async def on_file(path: Path, job_id: str, checksum: str) -> None:
        seen.append(checksum)

    incoming = Path(settings.src_dir)
    file_path = incoming / "dup.txt"
    file_path.write_text("duplicate", encoding="utf-8")
    checksum = file_checksum(file_path)

    state.record_job(checksum, "job1", "done", str(file_path))
    watcher = FileWatcher(settings, state, on_file)
    assert state.has_checksum(checksum)

    await watcher._handle_candidate(file_path)
    await asyncio.sleep(0.1)
    assert seen == []

    state.close()
