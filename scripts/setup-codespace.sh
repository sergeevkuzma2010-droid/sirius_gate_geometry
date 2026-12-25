#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
npm ci
npm run build
python -m venv backend/.venv
backend/.venv/bin/python -m pip install -e './backend'
# Never put keys in Git or overwrite an existing workspace's configuration.
backend/.venv/bin/python - <<'PY'
from pathlib import Path
import secrets
import os

path = Path('backend/.env')
if not path.exists():
    values = {
        'ENVIRONMENT': 'production',
        'DATABASE_URL': 'sqlite:///./codespace.db',
        'ORGANIZER_CODE': 'SG-' + secrets.token_hex(5).upper(),
        'SECURITY_SECRET': secrets.token_urlsafe(48),
        'CODE_HMAC_SECRET': secrets.token_urlsafe(48),
        'AI_ENABLED': 'false',
    }
    with os.fdopen(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), 'w') as file:
        file.write(''.join(f'{key}={value}\n' for key, value in values.items()))
PY
bash scripts/codespace-info.sh
