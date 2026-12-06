#!/usr/bin/env bash
# AINEX LOCAL Backend Sidecar — Linux/macOS
# Executa o bot.py em modo servidor (FastAPI) como sidecar do Tauri.

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "${SCRIPT_DIR}/../../../.." && pwd)"
BOT_PY="${PROJECT_ROOT}/core/ainex-core/src/ainex_core/bot.py"

if [[ ! -f "${BOT_PY}" ]]; then
    echo "ERRO: bot.py não encontrado em ${BOT_PY}" >&2
    exit 1
fi

python3 "${BOT_PY}" --server
