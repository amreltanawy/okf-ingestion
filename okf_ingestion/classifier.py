"""Modality classification for incoming source files."""

from __future__ import annotations

import re
from pathlib import Path
from urllib.parse import urlparse

from okf_ingestion.models import Modality

try:
    import magic
except (ImportError, OSError):  # pragma: no cover - platform libmagic
    magic = None  # type: ignore[assignment]

URL_PATTERN = re.compile(r"^https?://", re.IGNORECASE)

EXTENSION_MAP: dict[str, Modality] = {
    ".html": Modality.WEBSITE,
    ".htm": Modality.WEBSITE,
    ".url": Modality.WEBSITE,
    ".pdf": Modality.PDF,
    ".mp3": Modality.AUDIO,
    ".wav": Modality.AUDIO,
    ".m4a": Modality.AUDIO,
    ".flac": Modality.AUDIO,
    ".ogg": Modality.AUDIO,
    ".mp4": Modality.VIDEO,
    ".mov": Modality.VIDEO,
    ".mkv": Modality.VIDEO,
    ".webm": Modality.VIDEO,
    ".avi": Modality.VIDEO,
    ".png": Modality.IMAGE,
    ".jpg": Modality.IMAGE,
    ".jpeg": Modality.IMAGE,
    ".gif": Modality.IMAGE,
    ".webp": Modality.IMAGE,
    ".bmp": Modality.IMAGE,
    ".txt": Modality.TEXT,
    ".md": Modality.TEXT,
    ".json": Modality.TEXT,
    ".yaml": Modality.TEXT,
    ".yml": Modality.TEXT,
    ".csv": Modality.TEXT,
    ".log": Modality.TEXT,
}

MIME_MAP: dict[str, Modality] = {
    "text/html": Modality.WEBSITE,
    "application/pdf": Modality.PDF,
    "audio/": Modality.AUDIO,
    "video/": Modality.VIDEO,
    "image/": Modality.IMAGE,
    "text/": Modality.TEXT,
}


def _read_url_from_file(path: Path) -> str | None:
    """Extract URL from .url shortcut or plain text file."""
    text = path.read_text(encoding="utf-8", errors="ignore").strip()
    for line in text.splitlines():
        line = line.strip()
        if URL_PATTERN.match(line):
            return line
        if line.lower().startswith("url="):
            return line.split("=", 1)[1].strip()
    return None


def classify_file(path: Path) -> Modality:
    """Classify a file by extension, content sniffing, and light heuristics."""
    suffix = path.suffix.lower()
    if suffix in EXTENSION_MAP:
        modality = EXTENSION_MAP[suffix]
        if modality == Modality.WEBSITE and suffix in {".html", ".htm"}:
            content = path.read_text(encoding="utf-8", errors="ignore")[:4096].lower()
            if "<html" not in content:
                return Modality.TEXT
        return modality

    if suffix in {".url", ".txt"}:
        url = _read_url_from_file(path)
        if url and urlparse(url).scheme in {"http", "https"}:
            return Modality.WEBSITE

    if magic is not None:
        mime = magic.Magic(mime=True).from_file(str(path))
        for prefix, modality in MIME_MAP.items():
            if mime.startswith(prefix):
                if modality == Modality.AUDIO and mime.startswith("video/"):
                    return Modality.VIDEO
                return modality

    return Modality.TEXT
