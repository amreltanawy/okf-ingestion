#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"

if ! command -v rg >/dev/null 2>&1; then
  echo "Installing ripgrep..."
  brew install ripgrep
fi

if ! command -v opencode >/dev/null 2>&1; then
  echo "Installing OpenCode..."
  curl -fsSL https://opencode.ai/install | bash
fi

opencode --version
rg --version

OPENCODE_CONFIG="${HOME}/.config/opencode/opencode.json"
if [[ ! -f "${OPENCODE_CONFIG}" ]]; then
  mkdir -p "$(dirname "${OPENCODE_CONFIG}")"
  if [[ -f "${ROOT}/.sandcastle/opencode.json" ]]; then
    cp "${ROOT}/.sandcastle/opencode.json" "${OPENCODE_CONFIG}"
  else
    echo "WARN: .sandcastle/opencode.json not yet present — copy after sandcastle init"
  fi
fi

"${ROOT}/scripts/validate-omlx-models.sh"
echo "OpenCode setup OK"
