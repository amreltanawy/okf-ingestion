# OKF Source Ingestion Pipeline

Multimodal source-to-OKF v0.1 ingestion daemon. Watches `shared/src/incoming/` for new files, extracts content, enriches via local OMLX models, and writes validated OKF bundles to `shared/output/bundles/`.

Orchestration for autonomous development uses [Sandcastle](https://github.com/mattpocock/sandcastle) with **OpenCode** and **OMLX** (`Ornith-1.0-9B-mlx-4Bit`) — no cloud LLM API keys required.

## Architecture

```
shared/src/incoming/  →  ingestiond  →  OMLX :8000 (OpenAI-compatible)
                              ↓
                    shared/output/bundles/<job-id>/
                              ↓
                    git branch ingest/<modality>/<slug>
```

Services: `ingestiond`, `redis`, `chromadb`. ASR, OCR, enrichment, and embeddings all call the host OMLX server.

## Prerequisites

- Docker Desktop (macOS)
- OMLX running on port `8000` with required models loaded
- OpenCode + ripgrep for Sandcastle agent loops
- `gh` CLI for GitHub issue tracking

## Quickstart

```bash
# 1. Preflight OpenCode + OMLX models
./scripts/ensure-opencode.sh
./scripts/validate-omlx-models.sh

# 2. Configure environment
cp .env.example .env

# 3. Start services
docker compose up -d --build

# 4. Drop a file to ingest
cp tests/fixtures/sample.txt shared/src/incoming/

# 5. Check health
curl http://localhost:8090/health
```

## OMLX models (verified)

| Role | Model ID |
|------|----------|
| Sandcastle agent | `Ornith-1.0-9B-mlx-4Bit` |
| Enrichment / captions | `gemma-4-26b-a4b-it-4bit` |
| Embeddings | `Qwen3-Embedding-4B-4bit-DWQ` |
| ASR | `whisper-large-v3-turbo` |
| OCR | `Unlimited-OCR-MLX` |

OMLX uses standard OpenAI-compatible endpoints (`/v1/chat/completions`, `/v1/embeddings`, `/v1/audio/transcriptions`, `/v1/models`).

## Configuration

See [`.env.example`](.env.example). Key variables:

- `OMLX_ENDPOINT` — default `http://host.docker.internal:8000/v1`
- `LLM_MODEL`, `EMBEDDING_MODEL`, `ASR_MODEL`, `OCR_MODEL`
- `SRC_DIR`, `OUTPUT_DIR`, `STATE_DIR`
- `GIT_REPO_PATH`, `GIT_BRANCH_PREFIX`, `AUTO_PR`

## Development

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
pip install -e .

python -m okf_ingestion --version
pytest tests/ -v
mypy --strict okf_ingestion/
ruff check okf_ingestion/
ruff format --check okf_ingestion/
```

Docker tests:

```bash
docker compose --profile test run --rm tests
```

## Sandcastle agent loop

```bash
npm install
npm run sandcastle
```

Uses OpenCode + OMLX via [`.sandcastle/opencode.json`](.sandcastle/opencode.json). Processes GitHub issues labeled `sandcastle` with implement-then-review iterations.

## Folder contract

```
shared/
  src/incoming/   # drop files here
  src/processing/
  src/done/
  src/failed/
  output/bundles/
  output/manifests/
  output/logs/
  state/          # jobs.db + chromadb
```

## macOS bind-mount notes

Docker Desktop on macOS does not reliably propagate inotify events. The watcher uses **watchdog + 10s polling fallback**, 3s debounce, and 2 consecutive stable size checks before processing.

## Troubleshooting

| Issue | Fix |
|-------|-----|
| OMLX unreachable from container | Ensure OMLX is running; verify `host.docker.internal:8000` |
| Missing model | Run `./scripts/validate-omlx-models.sh` |
| Duplicate processing | Checksum dedup in `shared/state/jobs.db` |
| OpenCode not found | Run `./scripts/ensure-opencode.sh` |

## Adding a new extractor

1. Subclass `ExtractorBase` in `okf_ingestion/extractors/`
2. Register in `Pipeline._extractor_for`
3. Add classifier rules in `classifier.py`
4. Add fixture + test under `tests/test_extractors/`
