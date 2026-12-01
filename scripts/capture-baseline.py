#!/usr/bin/env python3
import datetime
import hashlib
import json
from pathlib import Path
import subprocess
import time
import urllib.parse
import urllib.request

root = Path(__file__).resolve().parent.parent
stamp = datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%SZ')
backup = root / 'backups' / stamp
backup.mkdir(parents=True)
info = json.loads(subprocess.check_output(['docker', 'inspect', 'ss13-bai01-prometheus']))[0]
active = Path(next(m['Source'] for m in info['Mounts'] if m['Destination'] == '/etc/prometheus/prometheus.yml'))
volume = next(m['Name'] for m in info['Mounts'] if m['Destination'] == '/prometheus')
assert volume == 'ss13-bai-01_prometheus-data'
assert info['State']['Running']
for source, name in [(active, 'prometheus.original.yml'), (Path('/home/deploy/ss13-bai-01/compose.yaml'), 'compose.original.yaml')]:
    (backup / name).write_bytes(source.read_bytes())


def api(path, params=None):
    url = 'http://127.0.0.1:9090' + path
    if params:
        url += '?' + urllib.parse.urlencode(params)
    with urllib.request.urlopen(url, timeout=15) as response:
        return json.load(response)


targets = api('/api/v1/targets')
assert {t['labels']['job'] for t in targets['data']['activeTargets']} == {'backend', 'node'}
assert all(t['health'] == 'up' and not t['lastError'] for t in targets['data']['activeTargets'])
historical_time = int(time.time()) - 120
history = {}
for expression in ['up{job="backend",instance="host.docker.internal:8080"}',
                   'jvm_memory_used_bytes{job="backend",instance="host.docker.internal:8080"}',
                   'up{job="node"}']:
    result = api('/api/v1/query', {'query': expression, 'time': historical_time})
    assert result['data']['result'], result
    history[expression] = result
pid = int(Path('/home/deploy/ss13-bai-01/backend.pid').read_text())
cmd = Path(f'/proc/{pid}/cmdline').read_bytes().replace(b'\0', b' ').decode()
assert 'java -jar /home/deploy/ss13-bai-01/' in cmd
state = {'backup_directory': str(backup), 'old_container_id': info['Id'], 'old_container_started': info['State']['StartedAt'],
         'old_args': info['Args'], 'old_image': info['Config']['Image'], 'volume': volume,
         'native_pid': pid, 'native_command': cmd, 'historical_time': historical_time,
         'history': history, 'targets': targets, 'config_sha256': hashlib.sha256(active.read_bytes()).hexdigest()}
(root / 'migration-baseline.json').write_text(json.dumps(state, indent=2) + '\n')
(backup / 'migration-baseline.json').write_text(json.dumps(state, indent=2) + '\n')
(backup / 'status-flags.json').write_text(json.dumps(api('/api/v1/status/flags'), indent=2) + '\n')
(backup / 'status-config.json').write_text(json.dumps(api('/api/v1/status/config'), indent=2) + '\n')
print(json.dumps(state, indent=2))
