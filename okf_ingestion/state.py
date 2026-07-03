"""SQLite job state for idempotency and deduplication."""

from __future__ import annotations

import sqlite3
from datetime import datetime
from pathlib import Path


class JobState:
    """Persistent job tracking in SQLite."""

    def __init__(self, db_path: str) -> None:
        """Open or create the jobs database."""
        self.db_path = db_path
        Path(db_path).parent.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(db_path, check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._init_schema()

    def _init_schema(self) -> None:
        """Create tables if missing."""
        self._conn.execute(
            """
            CREATE TABLE IF NOT EXISTS jobs (
                checksum TEXT PRIMARY KEY,
                job_id TEXT NOT NULL,
                status TEXT NOT NULL,
                source_path TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
            """
        )
        self._conn.commit()

    def has_checksum(self, checksum: str) -> bool:
        """Return True if checksum was already processed."""
        row = self._conn.execute(
            "SELECT 1 FROM jobs WHERE checksum = ? AND status IN ('done', 'processing')",
            (checksum,),
        ).fetchone()
        return row is not None

    def record_job(self, checksum: str, job_id: str, status: str, source_path: str) -> None:
        """Insert or update a job record."""
        now = datetime.utcnow().isoformat()
        self._conn.execute(
            """
            INSERT INTO jobs (checksum, job_id, status, source_path, updated_at)
            VALUES (?, ?, ?, ?, ?)
            ON CONFLICT(checksum) DO UPDATE SET
                job_id=excluded.job_id,
                status=excluded.status,
                source_path=excluded.source_path,
                updated_at=excluded.updated_at
            """,
            (checksum, job_id, status, source_path, now),
        )
        self._conn.commit()

    def close(self) -> None:
        """Close the database connection."""
        self._conn.close()
