#!/usr/bin/env bash
# Stops the NEW writer before starting the OLD writer. Never deletes a volume.
set -euo pipefail
ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
"$ROOT/scripts/compose.sh" stop -t 60
PID_FILE=/home/deploy/ss13-bai-01/backend.pid
if [[ -f "$PID_FILE" ]]; then
    PID="$(cat "$PID_FILE")"
    STATE="$(awk '{print $3}' "/proc/$PID/stat" 2>/dev/null || true)"
    if [[ -z "$STATE" || "$STATE" == Z ]]; then rm -- "$PID_FILE"; fi
fi
/home/deploy/ss13-bai-01/scripts/start-backend.sh
docker start ss13-bai01-prometheus
python3 - <<'PY'
import json,time,urllib.request
for _ in range(60):
    try:
        with urllib.request.urlopen('http://127.0.0.1:9090/api/v1/targets', timeout=5) as response:
            targets=json.load(response)['data']['activeTargets']
        if {t['labels']['job'] for t in targets} == {'backend','node'} and all(t['health']=='up' and not t['lastError'] for t in targets):
            print('Rollback verified: native backend and original backend/node jobs UP.')
            break
    except Exception:
        pass
    time.sleep(1)
else:
    raise RuntimeError('Rollback target verification failed; inspect logs.')
PY
