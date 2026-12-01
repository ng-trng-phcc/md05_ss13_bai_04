"""Stdlib helpers used by guest-side verification scripts."""
import hashlib
import json
from pathlib import Path
import subprocess
import time
import urllib.parse
import urllib.request

ROOT = Path(__file__).resolve().parent.parent


def compose(*args):
    return subprocess.check_output([str(ROOT / 'scripts/compose.sh'), *args], text=True).strip()


def cid(service='prometheus'):
    value = compose('ps', '-q', service)
    assert value, service + ' is not running'
    return value


def api(path, params=None):
    url = 'http://127.0.0.1:9090' + path
    if params:
        url += '?' + urllib.parse.urlencode(params)
    with urllib.request.urlopen(url, timeout=15) as response:
        return json.load(response)


def query(expression, timestamp=None):
    params = {'query': expression}
    if timestamp is not None:
        params['time'] = timestamp
    data = api('/api/v1/query', params)
    assert data['status'] == 'success' and data['data']['result'], data
    return data['data']['result']


def wait_targets(environment=None, after=None):
    last = None
    for _ in range(75):
        try:
            targets = api('/api/v1/targets')['data']['activeTargets']
            backend = [t for t in targets if t['labels'].get('job') == 'backend']
            node = [t for t in targets if t['labels'].get('job') == 'node']
            assert len(backend) == len(node) == 1
            assert backend[0]['scrapeUrl'] == 'http://ecommerce-api:8080/actuator/prometheus'
            assert all(t['health'] == 'up' and not t['lastError'] for t in backend + node)
            assert backend[0]['labels'].get('environment') == environment
            if after:
                import datetime
                import re
                # Ubuntu Python 3.10 requires microseconds, while Go emits ns RFC3339.
                stamp = re.sub(r'(\.\d{6})\d+', r'\1', backend[0]['lastScrape'])
                assert datetime.datetime.fromisoformat(stamp.replace('Z', '+00:00')).timestamp() > after
            return targets
        except Exception as error:
            last = error
            time.sleep(1)
    raise RuntimeError('Targets did not meet expected state: ' + str(last))


def snapshot():
    info = json.loads(subprocess.check_output(['docker', 'inspect', cid()]))[0]
    with urllib.request.urlopen('http://127.0.0.1:9090/metrics', timeout=15) as response:
        exposition = response.read().decode()
    metric_names = ['process_start_time_seconds', 'prometheus_config_last_reload_successful',
                    'prometheus_config_last_reload_success_timestamp_seconds']
    metrics = {}
    for line in exposition.splitlines():
        if line.split(' ', 1)[0] in metric_names:
            name, value = line.split()
            metrics[name] = float(value)
    assert set(metric_names) == set(metrics)
    mounted = subprocess.check_output(['docker', 'exec', info['Id'], 'cat', '/etc/prometheus/prometheus.yml'])
    return {'container_id': info['Id'], 'started_at': info['State']['StartedAt'],
            'restart_count': info['RestartCount'], 'metrics': metrics,
            'config': api('/api/v1/status/config')['data']['yaml'],
            'mounted_sha256': hashlib.sha256(mounted).hexdigest(),
            'host_sha256': hashlib.sha256((ROOT / 'prometheus.yml').read_bytes()).hexdigest(),
            'host_inode': (ROOT / 'prometheus.yml').stat().st_ino}
