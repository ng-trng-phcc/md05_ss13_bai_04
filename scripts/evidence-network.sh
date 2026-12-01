#!/usr/bin/env bash
sleep 3
clear
echo '$ ssh rikkei-deploy "docker network inspect ss13-compose-monitoring_default ..."'
ssh rikkei-deploy 'docker network inspect ss13-compose-monitoring_default --format "Network={{.Name}} Driver={{.Driver}} Subnet={{json .IPAM.Config}}{{range .Containers}}{{println}}{{.Name}} {{.IPv4Address}}{{end}}"'
echo; echo '$ ssh rikkei-deploy "./scripts/compose.sh exec -T prometheus nslookup ecommerce-api"'
ssh rikkei-deploy 'cd /home/deploy/ss13-bai-04 && ./scripts/compose.sh exec -T prometheus nslookup ecommerce-api'
echo; echo '$ ssh rikkei-deploy "docker run --rm --network ss13-compose-monitoring_default --entrypoint curl ss13-ecommerce-api:1.0 -i http://ecommerce-api:8080/api/products"'
ssh rikkei-deploy 'docker run --rm --network ss13-compose-monitoring_default --entrypoint /usr/bin/curl ss13-ecommerce-api:1.0 --noproxy "*" -sS -i http://ecommerce-api:8080/api/products'
echo; echo '$ ssh rikkei-deploy "docker run --rm ... curl http://ecommerce-api:8080/actuator/health"'
ssh rikkei-deploy 'docker run --rm --network ss13-compose-monitoring_default --entrypoint /usr/bin/curl ss13-ecommerce-api:1.0 --noproxy "*" -fsS http://ecommerce-api:8080/actuator/health'
