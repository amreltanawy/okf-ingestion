"""OKF Markdown renderer."""

from __future__ import annotations

from pathlib import Path

import yaml

from okf_ingestion.models import ConceptCandidate, OKFBundle


def _frontmatter(concept: ConceptCandidate) -> dict[str, object]:
    """Build YAML frontmatter for a concept file."""
    data: dict[str, object] = {
        "type": concept.type,
        "title": concept.title,
        "description": concept.description,
        "resource": concept.resource,
        "tags": concept.tags,
        "timestamp": concept.timestamp.isoformat(),
        "source_ref": concept.source_ref.path,
        "checksum": concept.source_ref.checksum,
        "review_status": concept.review_status.value,
        "confidence": concept.confidence,
    }
    data.update(concept.extension_fields)
    return data


def render_concept(concept: ConceptCandidate) -> str:
    """Render a single concept markdown file."""
    frontmatter = yaml.safe_dump(_frontmatter(concept), sort_keys=False).strip()
    link_lines = [
        f"- [{link.to_slug}]({link.to_slug}) ({link.similarity:.2f})"
        for link in concept.links
    ]
    body = concept.body.strip()
    if link_lines:
        body = f"{body}\n\n## Related\n\n" + "\n".join(link_lines)
    return f"---\n{frontmatter}---\n\n{body}\n"


def render_index(bundle: OKFBundle) -> str:
    """Render bundle table of contents."""
    lines = ["# Bundle Index", "", f"Job: `{bundle.job_id}`", ""]
    for concept in bundle.concepts:
        rel = f"concepts/{concept.slug}.md"
        lines.append(f"- [{concept.title}]({rel}) — `{concept.type}`")
    return "\n".join(lines) + "\n"


def render_log(bundle: OKFBundle) -> str:
    """Render bundle change log."""
    return "\n".join(
        [
            "# Bundle Log",
            "",
            f"- generated_at: {bundle.created_at.isoformat()}",
            f"- source_checksum: {bundle.source_checksum}",
            f"- modality: {bundle.modality.value}",
            f"- concept_count: {len(bundle.concepts)}",
            "",
        ]
    )


class Renderer:
    """Write OKF bundle files to disk."""

    def render_bundle(self, bundle: OKFBundle, output_dir: Path) -> Path:
        """Render all bundle files and return bundle root."""
        bundle_dir = output_dir / bundle.job_id
        concepts_dir = bundle_dir / "concepts"
        concepts_dir.mkdir(parents=True, exist_ok=True)
        (bundle_dir / "assets").mkdir(exist_ok=True)

        for concept in bundle.concepts:
            concept_path = concepts_dir / f"{concept.slug}.md"
            concept_path.parent.mkdir(parents=True, exist_ok=True)
            concept_path.write_text(render_concept(concept), encoding="utf-8")

        (bundle_dir / "index.md").write_text(render_index(bundle), encoding="utf-8")
        (bundle_dir / "log.md").write_text(render_log(bundle), encoding="utf-8")
        return bundle_dir
