#!/usr/bin/env python3
"""Use disposable curl helper on the DEFAULT Compose network, not host routing."""
import json
import subprocess
import time
from runtime import ROOT, cid

network = 'ss13-compose-monitoring_default'


def get(path):
    return subprocess.check_output(['docker', 'run', '--rm', '--network', network,
        '--entrypoint', '/usr/bin/curl', 'ss13-ecommerce-api:1.0', '--noproxy', '*', '-fsS',
        'http://ecommerce-api:8080' + path], stderr=subprocess.PIPE).decode()


for _ in range(60):
    try:
        health = json.loads(get('/actuator/health'))
        assert health['status'] == 'UP'
        break
    except Exception:
        time.sleep(1)
else:
    raise RuntimeError('Internal application did not become healthy')
products = json.loads(get('/api/products'))
assert len(products) == 4 and products[0]['name'] == 'Laptop'
assert json.loads(get('/api/products/1')) == products[0]
metrics = get('/actuator/prometheus')
assert '# HELP jvm_memory_used_bytes' in metrics and 'jvm_memory_used_bytes{' in metrics
(ROOT / 'docs' / 'application-metrics.txt').write_text(metrics)
print('GET http://ecommerce-api:8080/api/products -> 200', json.dumps(products))
print('GET http://ecommerce-api:8080/api/products/1 -> 200', json.dumps(products[0]))
print('GET http://ecommerce-api:8080/actuator/health -> 200', health)
print('GET http://ecommerce-api:8080/actuator/prometheus -> 200, real JVM metrics')
for _ in range(10):
    get('/api/products')
print('10 additional normal product requests generated; no mock metrics.')
print(subprocess.check_output(['docker', 'network', 'inspect', network,
    '--format', '{{.Name}} driver={{.Driver}} subnet={{json .IPAM.Config}} containers={{json .Containers}}']).decode())
backend = json.loads(subprocess.check_output(['docker', 'inspect', cid('ecommerce-api')]))[0]
assert not backend['HostConfig']['PortBindings']
assert backend['Config']['User'] == '10001:10001'
print('Backend user=', backend['Config']['User'], 'Host PortBindings=', backend['HostConfig']['PortBindings'])
