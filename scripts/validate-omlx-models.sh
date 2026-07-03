#!/usr/bin/env bash
set -euo pipefail

ENDPOINT="${OMLX_ENDPOINT:-http://127.0.0.1:8000/v1}"
REQUIRED_MODELS=(
  "Ornith-1.0-9B-mlx-4Bit"
  "gemma-4-26b-a4b-it-4bit"
  "Qwen3-Embedding-4B-4bit-DWQ"
  "whisper-large-v3-turbo"
  "Unlimited-OCR-MLX"
)

MODELS_JSON=$(curl -sf "${ENDPOINT}/models")
for model in "${REQUIRED_MODELS[@]}"; do
  echo "${MODELS_JSON}" | jq -e --arg m "$model" '.data[] | select(.id == $m)' >/dev/null \
    || { echo "ERROR: required model not loaded: $model"; exit 1; }
done
echo "All ${#REQUIRED_MODELS[@]} required OMLX models present"
