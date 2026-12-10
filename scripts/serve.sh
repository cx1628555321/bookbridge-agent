#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
if [[ -f .env ]]; then set -a; source .env; set +a; fi
exec .venv/bin/python -m uvicorn bookbridge.app:create_app --factory \
  --host "${BOOKBRIDGE_HOST:-127.0.0.1}" --port "${BOOKBRIDGE_PORT:-18088}" --workers 1
