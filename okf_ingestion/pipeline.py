"""Pipeline orchestration."""

from __future__ import annotations

import logging
import shutil
from datetime import datetime
from pathlib import Path

from okf_ingestion.classifier import classify_file
from okf_ingestion.embedder import Embedder
from okf_ingestion.enricher import Enricher
from okf_ingestion.extractors.base import ExtractorBase
from okf_ingestion.extractors.image import ImageExtractor
from okf_ingestion.extractors.media import MediaExtractor
from okf_ingestion.extractors.pdf import PDFExtractor
from okf_ingestion.extractors.text import TextExtractor
from okf_ingestion.extractors.website import WebsiteExtractor
from okf_ingestion.llm.client import OMLXClient
from okf_ingestion.models import JobManifest, Modality, OKFBundle, SourceRef
from okf_ingestion.publisher import Publisher
from okf_ingestion.renderer import Renderer
from okf_ingestion.settings import Settings
from okf_ingestion.state import JobState
from okf_ingestion.validator import Validator

logger = logging.getLogger(__name__)


class Pipeline:
    """End-to-end ingestion pipeline."""

    def __init__(self, settings: Settings, state: JobState) -> None:
        """Wire pipeline components."""
        self.settings = settings
        self.state = state
        self.client = OMLXClient(settings)
        self.enricher = Enricher(self.client)
        self.embedder = Embedder(settings, self.client)
        self.renderer = Renderer()
        self.validator = Validator()
        self.publisher = Publisher(settings)

    def _extractor_for(self, modality: Modality) -> ExtractorBase:
        """Return extractor for modality."""
        mapping = {
            Modality.WEBSITE: WebsiteExtractor(),
            Modality.PDF: PDFExtractor(self.client),
            Modality.AUDIO: MediaExtractor(self.client),
            Modality.VIDEO: MediaExtractor(self.client),
            Modality.IMAGE: ImageExtractor(self.client),
            Modality.TEXT: TextExtractor(),
        }
        return mapping[modality]

    async def process_file(
        self,
        path: Path,
        job_id: str,
        checksum: str,
        *,
        dry_run: bool = False,
    ) -> JobManifest:
        """Process a single claimed source file."""
        started = datetime.utcnow()
        modality = classify_file(path)
        source_ref = SourceRef(
            path=str(path),
            checksum=checksum,
            modality=modality,
            mime_type=None,
        )
        manifest = JobManifest(
            job_id=job_id,
            status="processing",
            source_path=str(path),
            source_checksum=checksum,
            modality=modality,
            started_at=started,
        )
        log_path = Path(self.settings.logs_dir) / f"{job_id}.log"
        log_path.parent.mkdir(parents=True, exist_ok=True)

        try:
            extractor = self._extractor_for(modality)
            artifacts = await extractor.extract(path, source_ref)
            if not artifacts:
                raise ValueError("No artifacts extracted from source")

            concepts = await self.enricher.enrich(artifacts, modality.value)
            concepts = await self.embedder.embed_concepts(concepts)
            bundle = OKFBundle(
                job_id=job_id,
                modality=modality,
                source_checksum=checksum,
                concepts=concepts,
            )
            bundle_dir = self.renderer.render_bundle(bundle, Path(self.settings.bundles_dir))
            validation = self.validator.validate_bundle(bundle_dir, job_id)
            self.publisher.write_validation_report(validation)
            if not validation.passed:
                raise ValueError(
                    f"Validation failed: {', '.join(issue.message for issue in validation.errors)}"
                )

            manifest.finished_at = datetime.utcnow()
            manifest.log_path = str(log_path)
            log_path.write_text(
                f"processed {path.name} modality={modality.value} concepts={len(concepts)}\n",
                encoding="utf-8",
            )
            self.publisher.finalize_success(
                path,
                bundle_dir,
                bundle,
                validation,
                manifest,
                dry_run=dry_run,
            )
            self.state.record_job(checksum, job_id, "done", str(path))
            return manifest
        except Exception as exc:
            logger.exception("Job %s failed", job_id)
            manifest.finished_at = datetime.utcnow()
            manifest.log_path = str(log_path)
            log_path.write_text(f"failed: {exc}\n", encoding="utf-8")
            self.publisher.finalize_failure(path, manifest, str(exc), dry_run=dry_run)
            self.state.record_job(checksum, job_id, "failed", str(path))
            return manifest

    async def process_once(self, filename: str, *, dry_run: bool = False) -> JobManifest:
        """Process a specific file already in incoming/."""
        incoming = Path(self.settings.src_dir) / filename
        if not incoming.exists():
            raise FileNotFoundError(incoming)
        from okf_ingestion.watcher import file_checksum

        checksum = file_checksum(incoming)
        processing = Path(self.settings.processing_dir) / filename
        shutil.move(incoming, processing)
        job_id = checksum[:12]
        self.state.record_job(checksum, job_id, "processing", str(processing))
        return await self.process_file(processing, job_id, checksum, dry_run=dry_run)
