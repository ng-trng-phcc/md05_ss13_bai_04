#!/usr/bin/env bash
# Preconditions: new ecommerce-api tested; firewall prepared; baseline recorded.
set -euo pipefail
ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"
[[ -f migration-baseline.json ]]
BACKUP="$(python3 -c 'import json;print(json.load(open("migration-baseline.json"))["backup_directory"])')"
docker inspect ss13-bai01-prometheus --format '{{.State.Running}}' | grep -Fx true
"$ROOT/scripts/compose.sh" config -q
"$ROOT/scripts/compose.sh" ps ecommerce-api
docker run --rm --network none --entrypoint promtool -v "$ROOT/prometheus.yml:/etc/prometheus/prometheus.yml:ro" prom/prometheus:v3.16.0 check config /etc/prometheus/prometheus.yml
trap 'echo "Migration failed; stopping new writer and restoring old environment" >&2; "$ROOT/scripts/rollback.sh"' ERR
docker stop --time 60 ss13-bai01-prometheus
[[ "$(docker inspect -f '{{.State.Running}}' ss13-bai01-prometheus)" == false ]]
# Consistent stopped-writer backup. Root helper only reads TSDB and writes archive.
# No privileged mode or Docker socket; helper never runs Prometheus.
docker run --rm --network none --user 0:0 --entrypoint /bin/tar \
  -v ss13-bai-01_prometheus-data:/tsdb:ro -v "$BACKUP:/backup" \
  prom/prometheus:v3.16.0 -czf /backup/prometheus-tsdb-stopped.tar.gz -C /tsdb .
sha256sum "$BACKUP/prometheus-tsdb-stopped.tar.gz"
python3 - <<'PY'
import json,os,signal,time
from pathlib import Path
state=json.loads(Path('migration-baseline.json').read_text())
pid=state['native_pid']
cmd=Path(f'/proc/{pid}/cmdline').read_bytes().replace(b'\0',b' ').decode()
assert cmd==state['native_command'], 'Native PID identity changed; refusing to stop.'
os.kill(pid,signal.SIGTERM)
for _ in range(30):
    stat=Path(f'/proc/{pid}/stat')
    if not stat.exists() or stat.read_text().split()[2]=='Z':
        Path('/home/deploy/ss13-bai-01/backend.pid').unlink(missing_ok=True)
        print('Native backend gracefully stopped:',pid)
        break
    time.sleep(1)
else:
    raise RuntimeError('Native process did not stop; no forced kill performed.')
PY
"$ROOT/scripts/compose.sh" up -d --no-build
"$ROOT/scripts/verify.sh"
trap - ERR
echo 'Migration verified; old writer and native process stopped; rollback resources preserved.'
