#!/usr/bin/env bash
sleep 3
clear
echo '$ ssh rikkei-deploy "cat /home/deploy/ss13-bai-04/prometheus.yml"'
ssh rikkei-deploy 'cat /home/deploy/ss13-bai-04/prometheus.yml'
echo; echo '$ ssh rikkei-deploy "python3 -c ... runtime.snapshot()"'
ssh rikkei-deploy 'cd /home/deploy/ss13-bai-04/scripts && python3 - <<"PY"
from runtime import snapshot,wait_targets
state=snapshot()
assert "environment: staging" not in state["config"]
assert state["host_sha256"]==state["mounted_sha256"]
print("MOUNTED FILE SHA256 =",state["mounted_sha256"])
print("ACTIVE CONFIG (before POST, backend section):")
active=state["config"]
part=active[active.index("- job_name: backend"):active.index("- job_name: node")]
print("\n".join(line for line in part.splitlines() if any(k in line for k in ["job_name", "metrics_path", "targets", "ecommerce-api", "environment"])))
print("No environment label in active config (file-only edit has NOT applied).")
print("Container ID=",state["container_id"])
print("StartedAt=",state["started_at"])
print("process_start_time_seconds=",state["metrics"]["process_start_time_seconds"])
for t in wait_targets(): print(t["labels"],t["health"],repr(t["lastError"]))
PY'
