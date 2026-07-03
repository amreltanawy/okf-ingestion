#!/usr/bin/env bash
set -euo pipefail
FILE="${1:?usage: run_once.sh <path-to-file>}"
cp "$FILE" shared/src/incoming/
docker compose exec ingestiond python -m okf_ingestion --once "$(basename "$FILE")"
