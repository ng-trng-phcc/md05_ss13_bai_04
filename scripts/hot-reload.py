#!/usr/bin/env python3
"""Controlled two-phase demonstration, with original final config restoration."""
import json
import os
from pathlib import Path
import subprocess
import sys
from runtime import ROOT, api, cid, snapshot, wait_targets

action = sys.argv[1]
record = ROOT / 'docs' / 'hot-reload.json'
original = ROOT / 'backups' / 'reload-original.yml'
active = ROOT / 'prometheus.yml'


def validate_and_write(contents):
    candidate = ROOT / 'backups' / 'reload-candidate.yml'
    candidate.write_bytes(contents)
    subprocess.run(['docker', 'run', '--rm', '--network', 'none', '--entrypoint', 'promtool',
                    '-v', str(candidate) + ':/etc/prometheus/prometheus.yml:ro',
                    'prom/prometheus:v3.16.0', 'check', 'config', '/etc/prometheus/prometheus.yml'], check=True)
    inode = active.stat().st_ino
    with active.open('wb') as stream:
        stream.write(contents)
        stream.flush()
        os.fsync(stream.fileno())
    assert active.stat().st_ino == inode


def same_process(before, after):
    for key in ['container_id', 'started_at', 'restart_count', 'host_inode']:
        assert before[key] == after[key], (key, before[key], after[key])
    assert before['metrics']['process_start_time_seconds'] == after['metrics']['process_start_time_seconds']
    assert after['metrics']['prometheus_config_last_reload_successful'] == 1
    assert after['metrics']['prometheus_config_last_reload_success_timestamp_seconds'] > before['metrics']['prometheus_config_last_reload_success_timestamp_seconds']
    assert after['host_sha256'] == after['mounted_sha256']


if action == 'prepare':
    wait_targets()
    before = snapshot()
    assert 'environment: staging' not in before['config']
    original.write_bytes(active.read_bytes())
    needle = b"      - targets: ['ecommerce-api:8080']\n"
    assert active.read_bytes().count(needle) == 1
    contents = active.read_bytes().replace(needle, needle + b"        labels:\n          environment: 'staging'\n")
    validate_and_write(contents)
    pending = snapshot()
    assert b"environment: 'staging'" in subprocess.check_output(['docker', 'exec', cid(), 'cat', '/etc/prometheus/prometheus.yml'])
    assert 'environment: staging' not in pending['config']
    assert before['config'] == pending['config']
    wait_targets()
    record.write_text(json.dumps({'before': before, 'pending': pending}, indent=2) + '\n')
    print('MOUNTED FILE: environment=staging present; SHA256 host/container match.')
    print('ACTIVE CONFIG: unchanged, no environment label; backend/node still UP.')
    print('Baseline ID=', before['container_id'], 'StartedAt=', before['started_at'])
    print('process_start_time_seconds=', before['metrics']['process_start_time_seconds'])
    print('prometheus_config_last_reload_success_timestamp_seconds=', before['metrics']['prometheus_config_last_reload_success_timestamp_seconds'])
elif action in ['apply', 'restore']:
    data = json.loads(record.read_text())
    if action == 'restore':
        validate_and_write(original.read_bytes())
    subprocess.run([str(ROOT / 'scripts/reload-prometheus.sh')], check=True)
    after = snapshot()
    label = 'staging' if action == 'apply' else None
    assert ('environment: staging' in after['config']) == (label is not None)
    same_process(data['before'], after)
    targets = wait_targets(label, after['metrics']['prometheus_config_last_reload_success_timestamp_seconds'])
    data['after' if action == 'apply' else 'restored'] = after
    data['targets_' + action] = targets
    record.write_text(json.dumps(data, indent=2) + '\n')
    print('ACTIVE CONFIG environment=', label)
    print('ID unchanged:', after['container_id'])
    print('StartedAt unchanged:', after['started_at'])
    print('process_start_time_seconds unchanged:', after['metrics']['process_start_time_seconds'])
    print('Reload successful:', after['metrics']['prometheus_config_last_reload_successful'])
    print('Reload timestamp:', after['metrics']['prometheus_config_last_reload_success_timestamp_seconds'])
    print('backend/node UP after a real post-reload scrape; no restart.')
elif action == 'status':
    data = json.loads(record.read_text())
    for stage in ['before', 'pending', 'after', 'restored']:
        if stage in data:
            state = data[stage]
            print(stage, json.dumps({k: state[k] for k in ['container_id', 'started_at', 'restart_count', 'metrics', 'host_inode']}))
else:
    raise ValueError(action)
