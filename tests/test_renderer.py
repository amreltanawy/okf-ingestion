"""Renderer and validator tests."""

from datetime import datetime
from pathlib import Path

from okf_ingestion.models import ConceptCandidate, Modality, OKFBundle, ReviewStatus, SourceRef
from okf_ingestion.renderer import Renderer
from okf_ingestion.validator import Validator


def _concept(slug: str, concept_type: str) -> ConceptCandidate:
    ref = SourceRef(path="/shared/src/incoming/a.txt", checksum="abc", modality=Modality.TEXT)
    return ConceptCandidate(
        slug=slug,
        type=concept_type,
        title="Sample",
        description="desc",
        body="Body text",
        tags=["demo"],
        resource="/shared/src/incoming/a.txt",
        timestamp=datetime(2026, 1, 1),
        source_ref=ref,
        review_status=ReviewStatus.DRAFTED,
    )


def test_renderer_and_validator(tmp_path: Path) -> None:
    """Rendered bundle passes validation."""
    bundle = OKFBundle(
        job_id="job123",
        modality=Modality.TEXT,
        source_checksum="abc",
        concepts=[_concept("text/sample", "text/section")],
        created_at=datetime(2026, 1, 1),
    )
    bundle_dir = Renderer().render_bundle(bundle, tmp_path)
    result = Validator().validate_bundle(bundle_dir, "job123")
    assert result.passed
    assert (bundle_dir / "index.md").exists()
    assert (bundle_dir / "log.md").exists()


def test_validator_missing_type(tmp_path: Path) -> None:
    """Validator catches missing type."""
    bundle_dir = tmp_path / "bad"
    concepts = bundle_dir / "concepts"
    concepts.mkdir(parents=True)
    (concepts / "bad.md").write_text("---\ntitle: x\n---\n\nbody\n", encoding="utf-8")
    (bundle_dir / "index.md").write_text("# index\n", encoding="utf-8")
    (bundle_dir / "log.md").write_text("# log\n", encoding="utf-8")
    result = Validator().validate_bundle(bundle_dir, "job")
    assert not result.passed
    assert any(issue.rule == "type_required" for issue in result.errors)
