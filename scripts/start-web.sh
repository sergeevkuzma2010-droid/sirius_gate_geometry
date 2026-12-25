#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/../backend"
# Production mode uses Alembic instead of creating tables on the fly.
if [[ "$(.venv/bin/python -c 'from app.config import get_settings; print(get_settings().environment)')" == production ]]; then
  .venv/bin/python -m alembic upgrade head
fi
exec .venv/bin/python -m uvicorn app.web:app --host 0.0.0.0 --port "${PORT:-4173}"
