#!/usr/bin/env bash
sleep 3
clear
echo '$ ssh rikkei-deploy "python3 /home/deploy/ss13-bai-04/scripts/hot-reload.py apply"'
echo '# Invokes promtool, then this real HTTP command on the Ubuntu Docker host:'
echo 'curl --fail-with-body -sS -o /dev/null -w "HTTP status: %{http_code}\n" -X POST http://127.0.0.1:9090/-/reload'
ssh rikkei-deploy 'python3 /home/deploy/ss13-bai-04/scripts/hot-reload.py apply' | tee /tmp/opencode/ss13-bai04/http-reload-output.txt
echo '# Empty response body is normal; above HTTP status comes from curl.'
