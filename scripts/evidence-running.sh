#!/usr/bin/env bash
sleep 3
clear
echo '$ ssh rikkei-deploy "cd /home/deploy/ss13-bai-04 && ./scripts/compose.sh ps"'
ssh rikkei-deploy 'cd /home/deploy/ss13-bai-04 && ./scripts/compose.sh ps; echo; docker ps -a --format "{{.Names}} {{.Image}} {{.Status}} {{.Ports}}"'
echo; echo '# Old native Java stopped; old Prometheus Exited; Node Exporter kept running.'
echo '$ ssh rikkei-deploy "./scripts/compose.sh exec -T ecommerce-api java -version"'
ssh rikkei-deploy 'cd /home/deploy/ss13-bai-04 && ./scripts/compose.sh exec -T ecommerce-api java -version'
