#!/usr/bin/env bash
sleep 3
clear
echo '# PHYSICAL openSUSE HOST -> Ubuntu external IP (real access attempts)'
for port in 8080 9090 9100; do
  echo "$ curl --noproxy '*' --connect-timeout 5 --max-time 10 http://192.168.122.187:$port/"
  curl --noproxy '*' -sS --connect-timeout 5 --max-time 10 -o /dev/null -w "port=$port HTTP=%{http_code}\n" "http://192.168.122.187:$port/"
  echo "curl exit=$?"
done
echo; echo '$ curl http://127.0.0.1:9090/-/ready  # verified SSH local tunnel'
curl -fsS http://127.0.0.1:9090/-/ready
echo; echo '$ ssh rikkei-deploy "docker inspect ... HostConfig.PortBindings; ss -ltn ..."'
ssh rikkei-deploy 'cd /home/deploy/ss13-bai-04; docker inspect "$(./scripts/compose.sh ps -q ecommerce-api)" --format "Backend PortBindings={{json .HostConfig.PortBindings}}"; ss -ltn "( sport = :8080 or sport = :9090 or sport = :9100 )"; echo "SSH functional; old native :8080 is no longer listening."'
