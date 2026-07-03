"""OKF v0.1 validator."""

from __future__ import annotations

import re
from datetime import datetime
from pathlib import Path

import yaml

from okf_ingestion.models import ValidationIssue, ValidationResult

LINK_RE = re.compile(r"\[[^\]]+\]\(([^)]+)\)")
RESERVED = {"index.md", "log.md"}


def _parse_frontmatter(content: str) -> tuple[dict[str, object], str]:
    """Split YAML frontmatter from markdown body."""
    if not content.startswith("---"):
        return {}, content
    parts = content.split("---", 2)
    if len(parts) < 3:
        return {}, content
    frontmatter = yaml.safe_load(parts[1]) or {}
    body = parts[2]
    return frontmatter, body


class Validator:
    """Validate rendered OKF bundles."""

    def validate_bundle(self, bundle_dir: Path, job_id: str) -> ValidationResult:
        """Validate all markdown files in a bundle."""
        errors: list[ValidationIssue] = []
        warnings: list[ValidationIssue] = []
        markdown_files = sorted(bundle_dir.rglob("*.md"))

        for md_file in markdown_files:
            rel = md_file.relative_to(bundle_dir).as_posix()
            content = md_file.read_text(encoding="utf-8")
            try:
                frontmatter, _ = _parse_frontmatter(content)
            except yaml.YAMLError as exc:
                errors.append(
                    ValidationIssue(
                        severity="error",
                        file=rel,
                        message=f"Malformed YAML: {exc}",
                        rule="yaml_parseable",
                    )
                )
                continue

            if rel in RESERVED:
                continue

            concept_type = frontmatter.get("type")
            if not concept_type or not str(concept_type).strip():
                errors.append(
                    ValidationIssue(
                        severity="error",
                        file=rel,
                        message="Missing non-empty type field",
                        rule="type_required",
                    )
                )

            tags = frontmatter.get("tags")
            if tags is not None and not isinstance(tags, list):
                errors.append(
                    ValidationIssue(
                        severity="error",
                        file=rel,
                        message="tags must be a list",
                        rule="tags_list",
                    )
                )

            timestamp = frontmatter.get("timestamp")
            if timestamp:
                try:
                    datetime.fromisoformat(str(timestamp).replace("Z", "+00:00"))
                except ValueError:
                    errors.append(
                        ValidationIssue(
                            severity="error",
                            file=rel,
                            message="timestamp must be ISO 8601",
                            rule="timestamp_iso8601",
                        )
                    )

            for field in ("title", "description", "resource", "tags"):
                if field not in frontmatter:
                    warnings.append(
                        ValidationIssue(
                            severity="warning",
                            file=rel,
                            message=f"Missing recommended field: {field}",
                            rule="recommended_fields",
                        )
                    )

            for match in LINK_RE.finditer(content):
                target = match.group(1)
                if target.startswith("http"):
                    continue
                normalized = target.lstrip("/")
                candidate = bundle_dir / normalized
                if not candidate.exists():
                    errors.append(
                        ValidationIssue(
                            severity="error",
                            file=rel,
                            message=f"Broken internal link: {target}",
                            rule="links_resolve",
                        )
                    )

        return ValidationResult(
            job_id=job_id,
            passed=not errors,
            errors=errors,
            warnings=warnings,
        )
