#!/usr/bin/env python3
import json
import subprocess
from runtime import ROOT, api, cid, compose, query, snapshot, wait_targets

targets = wait_targets()
print('TARGETS:', json.dumps(targets))
for job in ['backend', 'node']:
    result = query('up{job="' + job + '"}')
    # Old instance samples can remain within the lookback window after migration.
    current = [s for s in result if s['metric']['instance'] == ('ecommerce-api:8080' if job == 'backend' else 'host.docker.internal:9100')]
    assert len(current) == 1 and float(current[0]['value'][1]) == 1, result
    print('up current', job, current)
for expression in ['scrape_samples_scraped{job="backend",instance="ecommerce-api:8080"}',
                   'jvm_memory_used_bytes{job="backend",instance="ecommerce-api:8080"}']:
    result = query(expression)
    assert any(float(s['value'][1]) > 0 for s in result), result
    print(expression, '=>', json.dumps(result))
backend = json.loads(subprocess.check_output(['docker', 'inspect', cid('ecommerce-api')]))[0]
prometheus = json.loads(subprocess.check_output(['docker', 'inspect', cid()]))[0]
assert not backend['HostConfig']['PortBindings'], backend['HostConfig']['PortBindings']
assert set(backend['NetworkSettings']['Networks']) == set(prometheus['NetworkSettings']['Networks']) == {'ss13-compose-monitoring_default'}
bind = next(m for m in prometheus['Mounts'] if m['Destination'] == '/etc/prometheus/prometheus.yml')
assert bind['Type'] == 'bind' and not bind['RW'] and bind['Source'] == str(ROOT / 'prometheus.yml')
volume = next(m for m in prometheus['Mounts'] if m['Destination'] == '/prometheus')
assert volume['Name'] == 'ss13-bai-01_prometheus-data'
state = snapshot()
assert state['host_sha256'] == state['mounted_sha256']
print('READ-ONLY CONFIG BIND CHECKSUM:', state['host_sha256'])
print('VOLUME:', volume['Name'])
baseline = json.loads((ROOT / 'migration-baseline.json').read_text())
for expression, old in baseline['history'].items():
    result = query(expression, baseline['historical_time'])
    assert result == old['data']['result'], (expression, result, old)
    print('HISTORICAL EXACT MATCH:', expression, 'at', baseline['historical_time'], 'series=', len(result))
old_writer = json.loads(subprocess.check_output(['docker', 'inspect', 'ss13-bai01-prometheus']))[0]
assert not old_writer['State']['Running']
flags = api('/api/v1/status/flags')['data']
assert flags['web.enable-lifecycle'] == 'true'
assert flags['config.auto-reload'] == 'false'
assert flags['web.enable-admin-api'] == 'false'
print('FLAGS: lifecycle=true, auto-reload=false, admin-api=false')
print('PASS: service-DNS scraping, real metrics, historical samples and volume verified.')
