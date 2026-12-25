#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
# A previously-started process may still be running after attaching to VS Code.
if curl -fsS --max-time 2 http://127.0.0.1:4173/api/v1/ready >/dev/null 2>&1; then
  exit 0
fi
nohup env PORT=4173 bash scripts/start-web.sh > /tmp/sirius-gate-server.log 2>&1 < /dev/null &
for _ in $(seq 1 60); do
  if curl -fsS --max-time 2 http://127.0.0.1:4173/api/v1/ready >/dev/null 2>&1; then
    bash scripts/codespace-info.sh
    exit 0
  fi
  sleep 1
done
echo 'Sirius Gate did not become ready; inspect /tmp/sirius-gate-server.log' >&2
exit 1
