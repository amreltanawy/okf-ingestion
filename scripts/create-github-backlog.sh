#!/usr/bin/env bash
# Create GitHub labels and milestone issues for Sandcastle backlog.
set -euo pipefail

create_label() {
  local name="$1"
  local color="$2"
  local description="$3"
  gh label create "$name" --color "$color" --description "$description" --force 2>/dev/null || true
}

for label in \
  "source:website:0E8A16:Website/HTML sources" \
  "source:video:1D76DB:Video sources" \
  "source:audio:5319E7:Audio sources" \
  "source:pdf:D93F0B:PDF sources" \
  "source:image:FBCA04:Image sources" \
  "source:text:0E8A16:Text sources" \
  "stage:setup:0052CC:Project setup" \
  "stage:extract:006B75:Content extraction" \
  "stage:enrich:6F42C1:LLM enrichment" \
  "stage:render:C5DEF5:OKF rendering" \
  "stage:validate:BFD4F2:Validation" \
  "stage:docker:0366D6:Docker infrastructure" \
  "stage:docs:EDEDED:Documentation" \
  "priority:critical:B60205:Critical priority" \
  "priority:high:D93F0B:High priority" \
  "priority:medium:FBCA04:Medium priority"; do
  IFS=: read -r name color desc <<<"$label"
  create_label "$name" "$color" "$desc"
done

create_milestone() {
  gh api repos/:owner/:repo/milestones -f title="$1" -f state=open 2>/dev/null || true
}

create_milestone "M1: Project Foundation"
create_milestone "M2: File Ingestion Daemon"
create_milestone "M3: Content Extractors"
create_milestone "M4: LLM Enrichment Layer"
create_milestone "M5: OKF Rendering and Validation"
create_milestone "M6: Integration and Testing"

issue() {
  local title="$1"
  local body="$2"
  local labels="$3"
  gh issue create --title "$title" --body "$body" --label "$labels" || true
}

issue "Initialize Python project structure and dependencies" "Create pyproject.toml, requirements.txt, docker-compose.yml skeleton, okf_ingestion package with --version." "sandcastle,stage:setup,priority:critical"
issue "Define canonical intermediate schema" "Implement Pydantic models with mypy strict and round-trip tests." "sandcastle,stage:setup,priority:critical"
issue "Create Docker Compose topology" "ingestiond, redis, chromadb, tests profile, healthchecks." "sandcastle,stage:docker,priority:critical"
issue "Implement file watcher with macOS-safe polling fallback" "watchdog + polling, debounce, stability, dedup, atomic claim." "sandcastle,stage:setup,priority:high"
issue "Implement modality classifier" "Extension and content sniffing for 6 modalities." "sandcastle,stage:extract,priority:high"
issue "Website/HTML extractor" "trafilatura + BS4 website extractor." "sandcastle,stage:extract,source:website,priority:high"
issue "PDF extractor" "PyMuPDF with scanned PDF OCR routing." "sandcastle,stage:extract,source:pdf,priority:high"
issue "Audio/Video extractor (ASR)" "ffmpeg + OMLX whisper transcription." "sandcastle,stage:extract,source:video,source:audio,priority:high"
issue "Image extractor (OCR + captioning)" "OMLX OCR and gemma captioning." "sandcastle,stage:extract,source:image,priority:medium"
issue "Plain text extractor" "Normalize and section text formats." "sandcastle,stage:extract,source:text,priority:medium"
issue "OMLX model client adapter" "openai.AsyncOpenAI wrapper with retry and typed methods." "sandcastle,stage:enrich,priority:critical"
issue "Concept enrichment service" "Gemma enrichment to ConceptCandidate." "sandcastle,stage:enrich,priority:high"
issue "Embedding and dedup service" "Qwen embeddings + ChromaDB dedup/links." "sandcastle,stage:enrich,priority:medium"
issue "OKF concept renderer" "YAML frontmatter markdown, index.md, log.md." "sandcastle,stage:render,priority:high"
issue "OKF validator" "OKF v0.1 validation rules and manifest report." "sandcastle,stage:validate,priority:high"
issue "Bundle publisher and Git integration" "Write bundles, git branch, optional PR." "sandcastle,stage:render,priority:high"
issue "End-to-end pipeline integration" "Wire pipeline in main.py with --once and --dry-run." "sandcastle,stage:setup,priority:critical"
issue "Integration test suite" "pytest with mocked OMLX, docker compose test profile." "sandcastle,stage:validate,priority:high"
issue "README and operational docs" "Quickstart, OMLX setup, troubleshooting." "sandcastle,stage:docs,priority:medium"

echo "Labels and issues created."
