"""Classifier tests."""

from pathlib import Path

from okf_ingestion.classifier import classify_file
from okf_ingestion.models import Modality


def test_classify_html(fixtures_dir: Path) -> None:
    """HTML files classify as website."""
    assert classify_file(fixtures_dir / "sample.html") == Modality.WEBSITE


def test_classify_text(fixtures_dir: Path) -> None:
    """Markdown/text files classify as text."""
    assert classify_file(fixtures_dir / "sample.txt") == Modality.TEXT


def test_classify_pdf_by_extension(tmp_path: Path) -> None:
    """PDF extension maps to pdf modality."""
    path = tmp_path / "doc.pdf"
    path.write_bytes(b"%PDF-1.4\n")
    assert classify_file(path) == Modality.PDF


def test_classify_audio_extension(tmp_path: Path) -> None:
    """Audio extension maps to audio modality."""
    path = tmp_path / "clip.mp3"
    path.write_bytes(b"ID3")
    assert classify_file(path) == Modality.AUDIO


def test_classify_image_extension(tmp_path: Path) -> None:
    """Image extension maps to image modality."""
    path = tmp_path / "shot.png"
    path.write_bytes(b"\x89PNG\r\n\x1a\n")
    assert classify_file(path) == Modality.IMAGE


def test_classify_video_extension(tmp_path: Path) -> None:
    """Video extension maps to video modality."""
    path = tmp_path / "clip.mp4"
    path.write_bytes(b"\x00\x00\x00 ftyp")
    assert classify_file(path) == Modality.VIDEO
