#!/usr/bin/env bash
# 20x browse traffic with normal checkout. Usage: chaos/traffic-surge.sh <result-name>
set -u
cd "$(dirname "$0")/.."
(sleep 30; docker stats --no-stream --format '{{.Name}} {{.CPUPerc}}' |
  grep -E 'storm-breaker-(haproxy|storefront|catalog|checkout)'; uptime) > /tmp/stats.txt 2>&1 &
docker run --rm -i --network storm-breaker_default grafana/k6:1.2.3 run --quiet --log-output=none - \
  < loadtest/surge.js 2>&1 | tee "docs/results/$1.txt"
wait
tee -a "docs/results/$1.txt" < /tmp/stats.txt
