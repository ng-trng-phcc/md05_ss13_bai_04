#!/usr/bin/env bash
# Ubuntu admin only. Preserves the old bridge rule for rollback.
set -euo pipefail
[[ "$EUID" -eq 0 ]] || { echo 'Run via sudo on Ubuntu' >&2; exit 1; }
ACTION="${1:-apply}"
[[ "$ACTION" == apply || "$ACTION" == remove ]] || exit 2
NET=ss13-compose-monitoring_default
ID="$(docker network inspect "$NET" --format '{{.Id}}')"
SUBNET="$(docker network inspect "$NET" --format '{{(index .IPAM.Config 0).Subnet}}')"
BRIDGE="br-${ID:0:12}"
IP=172.17.0.1
ip link show "$BRIDGE" >/dev/null
ip -4 addr show docker0 | grep -Fq "inet $IP/"
echo "Source=$SUBNET Interface=$BRIDGE Destination=$IP:9100"
if [[ "$ACTION" == apply ]]; then
    ufw allow in on "$BRIDGE" from "$SUBNET" to "$IP" port 9100 proto tcp comment 'ss13-bai04-node-scrape'
else
    ufw --force delete allow in on "$BRIDGE" from "$SUBNET" to "$IP" port 9100 proto tcp
fi
ufw status numbered
