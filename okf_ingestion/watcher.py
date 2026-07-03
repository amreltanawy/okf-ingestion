"""File watcher with macOS-safe polling fallback."""

from __future__ import annotations

import asyncio
import hashlib
import logging
import os
import time
import uuid
from collections.abc import Awaitable, Callable
from pathlib import Path

from watchdog.events import FileSystemEvent, FileSystemEventHandler
from watchdog.observers import Observer
from watchdog.observers.polling import PollingObserver

from okf_ingestion.settings import Settings
from okf_ingestion.state import JobState

logger = logging.getLogger(__name__)

IGNORED_NAMES = {".DS_Store"}
IGNORED_SUFFIXES = {".tmp", ".part"}
IGNORED_PREFIXES = ("~$",)


def should_ignore(path: Path) -> bool:
    """Return True for transient or system files."""
    name = path.name
    if name in IGNORED_NAMES:
        return True
    if any(name.startswith(prefix) for prefix in IGNORED_PREFIXES):
        return True
    return any(name.endswith(suffix) for suffix in IGNORED_SUFFIXES)


def file_checksum(path: Path) -> str:
    """Compute SHA-256 checksum for a file."""
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


class IncomingHandler(FileSystemEventHandler):
    """Watchdog handler that queues candidate files."""

    def __init__(self, queue: asyncio.Queue[Path]) -> None:
        """Store asyncio queue for discovered files."""
        self.queue = queue

    def on_created(self, event: FileSystemEvent) -> None:
        """Enqueue created files."""
        if event.is_directory:
            return
        path = Path(str(event.src_path))
        if not should_ignore(path):
            self.queue.put_nowait(path)

    def on_modified(self, event: FileSystemEvent) -> None:
        """Enqueue modified files."""
        self.on_created(event)


class FileWatcher:
    """Hybrid watchdog + polling file watcher."""

    def __init__(
        self,
        settings: Settings,
        state: JobState,
        on_file: Callable[[Path, str, str], Awaitable[None]],
    ) -> None:
        """Configure watcher paths and callbacks."""
        self.settings = settings
        self.state = state
        self.on_file = on_file
        self.incoming = Path(settings.src_dir)
        self.processing = Path(settings.processing_dir)
        self._seen_sizes: dict[Path, tuple[int, int]] = {}
        self._pending: dict[Path, float] = {}
        self._queue: asyncio.Queue[Path] = asyncio.Queue()
        self._observer = Observer()
        self._polling = PollingObserver(timeout=self.settings.poll_interval_seconds)

    async def _is_stable(self, path: Path) -> bool:
        """Require unchanged file size across consecutive checks."""
        if not path.exists():
            return False
        size = path.stat().st_size
        prev = self._seen_sizes.get(path)
        self._seen_sizes[path] = (size, prev[0] if prev else size)
        if prev is None:
            return False
        last_two = (prev[0], size)
        return len({*last_two}) == 1 and self._seen_sizes[path][1] == size

    def _claim_file(self, path: Path) -> Path | None:
        """Atomically move file from incoming to processing."""
        if not path.exists():
            return None
        target = self.processing / path.name
        if target.exists():
            target = self.processing / f"{uuid.uuid4().hex}_{path.name}"
        os.rename(path, target)
        return target

    async def _handle_candidate(self, path: Path) -> None:
        """Debounce, stability-check, dedup, and dispatch a file."""
        now = time.monotonic()
        self._pending[path] = now
        await asyncio.sleep(self.settings.debounce_seconds)
        if self._pending.get(path, 0) != now:
            return
        if not path.exists() or should_ignore(path):
            return

        for _ in range(self.settings.stability_checks):
            if not await self._is_stable(path):
                await asyncio.sleep(self.settings.poll_interval_seconds)
                return

        checksum = file_checksum(path)
        if self.state.has_checksum(checksum):
            logger.info("Skipping duplicate checksum %s for %s", checksum, path)
            return

        claimed = self._claim_file(path)
        if claimed is None:
            return

        job_id = uuid.uuid4().hex[:12]
        self.state.record_job(checksum, job_id, "processing", str(claimed))
        await self.on_file(claimed, job_id, checksum)

    async def _poll_loop(self) -> None:
        """Periodic directory scan fallback for macOS bind mounts."""
        while True:
            if self.incoming.exists():
                for path in self.incoming.iterdir():
                    if path.is_file() and not should_ignore(path):
                        await self._queue.put(path)
            await asyncio.sleep(self.settings.poll_interval_seconds)

    async def _worker_loop(self) -> None:
        """Process queued file events."""
        while True:
            path = await self._queue.get()
            try:
                await self._handle_candidate(path)
            except Exception:
                logger.exception("Failed handling file %s", path)
            finally:
                self._queue.task_done()

    async def run(self) -> None:
        """Start watcher loops."""
        self.incoming.mkdir(parents=True, exist_ok=True)
        self.processing.mkdir(parents=True, exist_ok=True)
        handler = IncomingHandler(self._queue)
        self._observer.schedule(handler, str(self.incoming), recursive=False)
        self._polling.schedule(handler, str(self.incoming), recursive=False)
        self._observer.start()
        self._polling.start()
        logger.info("Watcher started on %s", self.incoming)
        await asyncio.gather(self._poll_loop(), self._worker_loop())

    def stop(self) -> None:
        """Stop observer threads."""
        self._observer.stop()
        self._polling.stop()
        self._observer.join(timeout=5)
        self._polling.join(timeout=5)
