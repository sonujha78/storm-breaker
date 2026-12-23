#!/usr/bin/env bash
# Usage: loadtest/run.sh <result-name>
set -u -o pipefail
cd "$(dirname "$0")/.."
mkdir -p docs/results
docker run --rm -i --network storm-breaker_default grafana/k6:1.2.3 run --quiet --log-output=none - \
  < loadtest/baseline.js 2>&1 | tee "docs/results/$1.txt"
