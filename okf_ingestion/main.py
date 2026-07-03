"""FastAPI daemon entrypoint."""

from __future__ import annotations

import argparse
import asyncio
import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI

from okf_ingestion import __version__
from okf_ingestion.pipeline import Pipeline
from okf_ingestion.settings import get_settings
from okf_ingestion.state import JobState
from okf_ingestion.watcher import FileWatcher

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

settings = get_settings()
state: JobState | None = None
pipeline: Pipeline | None = None
watcher: FileWatcher | None = None


def _ensure_runtime() -> tuple[JobState, Pipeline, Settings]:
    """Initialize stateful runtime components."""
    global state, pipeline
    if state is None or pipeline is None:
        state = JobState(str(Path(settings.state_dir) / "jobs.db"))
        pipeline = Pipeline(settings, state)
    return state, pipeline, settings


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    """Start background watcher when serving."""
    global watcher
    _, active_pipeline, active_settings = _ensure_runtime()
    job_state, _, _ = _ensure_runtime()

    async def on_file(path: Path, job_id: str, checksum: str) -> None:
        await active_pipeline.process_file(path, job_id, checksum)

    watcher = FileWatcher(active_settings, job_state, on_file)
    task = asyncio.create_task(watcher.run())
    yield
    if watcher:
        watcher.stop()
    task.cancel()


app = FastAPI(title="OKF Ingestion Daemon", version=__version__, lifespan=lifespan)


@app.get("/health")
async def health() -> dict[str, str]:
    """Health endpoint."""
    return {"status": "ok", "version": __version__}


@app.get("/version")
async def version() -> dict[str, str]:
    """Return package version."""
    return {"version": __version__}


def build_parser() -> argparse.ArgumentParser:
    """CLI argument parser."""
    parser = argparse.ArgumentParser(description="OKF ingestion daemon")
    parser.add_argument("--version", action="store_true", help="Print version and exit")
    parser.add_argument("--once", metavar="FILE", help="Process a single incoming file")
    parser.add_argument("--dry-run", action="store_true", help="Skip git and file moves")
    parser.add_argument("--serve", action="store_true", help="Run FastAPI daemon")
    return parser


async def run_cli(args: argparse.Namespace) -> int:
    """Execute CLI mode."""
    if args.version:
        print(__version__)
        return 0

    _, active_pipeline, active_settings = _ensure_runtime()
    job_state, _, _ = _ensure_runtime()

    if args.once:
        await active_pipeline.process_once(args.once, dry_run=args.dry_run)
        return 0

    async def on_file(path: Path, job_id: str, checksum: str) -> None:
        await active_pipeline.process_file(path, job_id, checksum, dry_run=args.dry_run)

    local_watcher = FileWatcher(active_settings, job_state, on_file)
    try:
        await local_watcher.run()
    finally:
        local_watcher.stop()
    return 0


def main() -> None:
    """Module entrypoint."""
    parser = build_parser()
    args = parser.parse_args()
    if args.version:
        print(__version__)
        return
    if args.serve:
        import uvicorn

        uvicorn.run("okf_ingestion.main:app", host="0.0.0.0", port=8080, reload=False)
        return
    raise SystemExit(asyncio.run(run_cli(args)))
