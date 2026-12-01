#!/usr/bin/env bash
sleep 3
clear
echo '$ ssh rikkei-deploy "python3 ... compare baseline with LIVE runtime snapshot"'
ssh rikkei-deploy 'cd /home/deploy/ss13-bai-04/scripts && python3 - <<"PY"
import json
from runtime import ROOT,snapshot,wait_targets
before=json.loads((ROOT/"docs/hot-reload.json").read_text())["before"]
after=snapshot()
assert "environment: staging" in after["config"]
print("LIVE ACTIVE CONFIG backend target now contains environment=staging:")
active=after["config"]
part=active[active.index("- job_name: backend"):active.index("- job_name: node")]
print("\n".join(line for line in part.splitlines() if any(k in line for k in ["job_name", "metrics_path", "targets", "ecommerce-api", "environment", "labels"])))
for key in ["container_id","started_at","restart_count"]:
    assert before[key]==after[key]
    print(key,"BEFORE =",before[key]); print(key,"AFTER  =",after[key],"UNCHANGED")
key="process_start_time_seconds"
assert before["metrics"][key]==after["metrics"][key]
print(key,"BEFORE/AFTER =",before["metrics"][key],after["metrics"][key],"UNCHANGED")
print("prometheus_config_last_reload_successful=",after["metrics"]["prometheus_config_last_reload_successful"])
print("Reload timestamp BEFORE/AFTER=",before["metrics"]["prometheus_config_last_reload_success_timestamp_seconds"],after["metrics"]["prometheus_config_last_reload_success_timestamp_seconds"])
for t in wait_targets("staging"): print("TARGET",t["labels"],t["health"],repr(t["lastError"]))
PY'
