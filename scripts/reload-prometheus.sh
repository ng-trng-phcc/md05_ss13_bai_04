#!/usr/bin/env bash
# Ubuntu guest: validate the current mounted file, then HTTP POST (no restart).
set -euo pipefail
ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
CID="$("$ROOT/scripts/compose.sh" ps -q prometheus)"
[[ -n "$CID" ]]
docker exec "$CID" promtool check config /etc/prometheus/prometheus.yml
curl --fail-with-body -sS -o /dev/null -w 'HTTP status: %{http_code}\n' \
    -X POST http://127.0.0.1:9090/-/reload
