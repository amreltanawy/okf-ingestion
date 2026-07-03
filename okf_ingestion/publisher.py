"""Bundle publisher and Git integration."""

from __future__ import annotations

import json
import logging
import re
import shutil
import subprocess
from pathlib import Path

from okf_ingestion.models import JobManifest, OKFBundle, ValidationResult
from okf_ingestion.settings import Settings

logger = logging.getLogger(__name__)


def _slugify(value: str) -> str:
    """Create a branch-safe slug."""
    return re.sub(r"[^a-z0-9-]+", "-", value.lower()).strip("-") or "bundle"


class Publisher:
    """Publish validated bundles and optionally create git branches."""

    def __init__(self, settings: Settings) -> None:
        """Store settings."""
        self.settings = settings

    def write_manifest(self, manifest: JobManifest) -> Path:
        """Write manifest JSON to output/manifests."""
        manifests_dir = Path(self.settings.manifests_dir)
        manifests_dir.mkdir(parents=True, exist_ok=True)
        path = manifests_dir / f"{manifest.job_id}.json"
        path.write_text(manifest.model_dump_json(indent=2), encoding="utf-8")
        return path

    def publish_git(
        self,
        bundle_dir: Path,
        bundle: OKFBundle,
        *,
        dry_run: bool = False,
    ) -> str | None:
        """Create git branch and commit bundle files."""
        if dry_run:
            return None

        repo = Path(self.settings.git_repo_path)
        if not (repo / ".git").exists():
            logger.warning("Git repo not found at %s; skipping git publish", repo)
            return None

        slug = _slugify(bundle.concepts[0].title if bundle.concepts else bundle.job_id)
        branch = f"{self.settings.git_branch_prefix}/{bundle.modality.value}/{slug}"
        git_bundle_dir = repo / "ingest-bundles" / bundle.job_id
        if git_bundle_dir.exists():
            shutil.rmtree(git_bundle_dir)
        shutil.copytree(bundle_dir, git_bundle_dir)

        subprocess.run(["git", "-C", str(repo), "checkout", "-B", branch], check=True)
        subprocess.run(
            ["git", "-C", str(repo), "add", str(git_bundle_dir.relative_to(repo))],
            check=True,
        )
        subprocess.run(
            [
                "git",
                "-C",
                str(repo),
                "commit",
                "-m",
                f"feat(ingest): add OKF bundle {bundle.job_id}",
            ],
            check=True,
        )

        if self.settings.auto_pr:
            subprocess.run(
                [
                    "gh",
                    "pr",
                    "create",
                    "--title",
                    f"Ingest {bundle.modality.value}: {slug}",
                    "--body",
                    f"Automated OKF bundle for job {bundle.job_id}",
                ],
                cwd=repo,
                check=False,
            )
        return branch

    def finalize_success(
        self,
        source_path: Path,
        bundle_dir: Path,
        bundle: OKFBundle,
        validation: ValidationResult,
        manifest: JobManifest,
        *,
        dry_run: bool = False,
    ) -> JobManifest:
        """Move source to done and publish bundle."""
        branch = self.publish_git(bundle_dir, bundle, dry_run=dry_run)
        if not dry_run:
            done_target = Path(self.settings.done_dir) / source_path.name
            shutil.move(str(source_path), str(done_target))
        manifest.status = "success"
        manifest.bundle_path = str(bundle_dir)
        manifest.git_branch = branch
        manifest.validation = validation
        self.write_manifest(manifest)
        return manifest

    def finalize_failure(
        self,
        source_path: Path,
        manifest: JobManifest,
        error: str,
        *,
        dry_run: bool = False,
    ) -> JobManifest:
        """Move source to failed and write error manifest."""
        manifest.status = "failed"
        manifest.error = error
        if not dry_run and source_path.exists():
            failed_target = Path(self.settings.failed_dir) / source_path.name
            shutil.move(str(source_path), str(failed_target))
        self.write_manifest(manifest)
        return manifest

    def write_validation_report(self, validation: ValidationResult) -> Path:
        """Persist validation report alongside manifest."""
        path = Path(self.settings.manifests_dir) / f"{validation.job_id}-validation.json"
        path.write_text(
            json.dumps(validation.model_dump(), indent=2, default=str),
            encoding="utf-8",
        )
        return path
