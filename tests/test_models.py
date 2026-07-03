"""Model serialization tests."""

from datetime import datetime

from okf_ingestion.models import (
    ConceptCandidate,
    ExtractedArtifact,
    Modality,
    ReviewStatus,
    SourceRef,
)


def test_source_ref_round_trip() -> None:
    """SourceRef serializes and deserializes."""
    ref = SourceRef(path="/shared/src/incoming/a.pdf", checksum="abc", modality=Modality.PDF)
    restored = SourceRef.model_validate_json(ref.model_dump_json())
    assert restored.checksum == "abc"
    assert restored.modality == Modality.PDF


def test_concept_candidate_round_trip() -> None:
    """ConceptCandidate keeps extension fields."""
    ref = SourceRef(path="x", checksum="1", modality=Modality.TEXT)
    concept = ConceptCandidate(
        slug="text/sample",
        type="text/section",
        title="Sample",
        description="desc",
        body="body",
        source_ref=ref,
        review_status=ReviewStatus.DRAFTED,
        timestamp=datetime(2026, 1, 1),
        extension_fields={"artifact_id": "a1"},
    )
    payload = concept.model_dump_json()
    restored = ConceptCandidate.model_validate_json(payload)
    assert restored.extension_fields["artifact_id"] == "a1"


def test_extracted_artifact_defaults() -> None:
    """ExtractedArtifact has expected defaults."""
    ref = SourceRef(path="x", checksum="1", modality=Modality.WEBSITE)
    artifact = ExtractedArtifact(artifact_id="id", source_ref=ref, text="hello")
    assert artifact.links == []
    assert artifact.confidence == 1.0
