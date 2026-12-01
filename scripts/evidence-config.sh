#!/usr/bin/env bash
sleep 3
clear
echo '$ ssh rikkei-deploy "cat /home/deploy/ss13-bai-04/prometheus.yml"'
ssh rikkei-deploy 'cat /home/deploy/ss13-bai-04/prometheus.yml'
echo; echo '$ ssh rikkei-deploy "./scripts/compose.sh exec -T prometheus promtool check config ..."'
ssh rikkei-deploy 'cd /home/deploy/ss13-bai-04 && ./scripts/compose.sh exec -T prometheus promtool check config /etc/prometheus/prometheus.yml'
