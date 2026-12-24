#!/usr/bin/env bash
# Slow database + one hot product. Usage: chaos/cache-stampede.sh <result-name>
set -u
cd "$(dirname "$0")/.."
API=http://localhost:8474/proxies/db/toxics
reads() { curl -s localhost:8001/metrics | awk '/^catalog_db_reads_total /{print int($2)}'; }
trap 'curl -s -X DELETE "$API/slowdb"; echo "latency removed"' EXIT

curl -fsS -X POST "$API" -d '{"name":"slowdb","type":"latency","attributes":{"latency":300}}' || exit 1
echo
START=$(reads)
docker run --rm -i --network storm-breaker_default grafana/k6:1.2.3 run --quiet --log-output=none -e URL="${URL:-}" - \
  < loadtest/hotkey.js 2>&1 | tee "docs/results/$1.txt"
echo "database reads: $(( $(reads) - START ))" | tee -a "docs/results/$1.txt"
