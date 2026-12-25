#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
if [[ -n "${CODESPACE_NAME:-}" ]]; then
  printf '\nОткрыть Sirius Gate: https://%s-4173.%s\n' "$CODESPACE_NAME" "${GITHUB_CODESPACES_PORT_FORWARDING_DOMAIN:-app.github.dev}"
else
  printf '\nОткрыть Sirius Gate: http://localhost:4173\n'
fi
# Output only the organizer's code to the owner of this private terminal.
if [[ -f backend/.env ]]; then
  grep '^ORGANIZER_CODE=' backend/.env || true
fi
printf 'Вход: код организатора → Песочница → Динамическая геометрия.\n'
