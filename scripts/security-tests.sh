#!/usr/bin/env bash
# Run on the PHYSICAL workstation, not inside Ubuntu.
set -u
FAILED=0
for PORT in 8080 9090 9100; do
    echo "Physical workstation -> http://192.168.122.187:$PORT/"
    curl --noproxy '*' --connect-timeout 5 --max-time 10 -sS -o /dev/null \
        -w "port=$PORT HTTP=%{http_code}\n" "http://192.168.122.187:$PORT/"
    STATUS=$?
    echo "curl exit=$STATUS"
    [[ "$STATUS" -ne 0 ]] || FAILED=1
done
curl -fsS http://127.0.0.1:9090/-/ready || FAILED=1
ssh -o BatchMode=yes -o ConnectTimeout=5 rikkei-deploy 'echo SSH_STILL_FUNCTIONAL; cd /home/deploy/ss13-bai-04; docker inspect "$(./scripts/compose.sh ps -q ecommerce-api)" --format "Backend PortBindings={{json .HostConfig.PortBindings}}"; ss -ltn "( sport = :8080 or sport = :9090 or sport = :9100 )"' || FAILED=1
exit "$FAILED"
