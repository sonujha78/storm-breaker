#!/usr/bin/env bash
# Run load and execute a deploy command in the middle of it.
# Usage: chaos/bad-release.sh <result-name> <deploy command...>
set -u
cd "$(dirname "$0")/.."
NAME=$1; shift
(sleep 15; "$@" > /tmp/deploy.log 2>&1; echo "deploy exit code: $?" >> /tmp/deploy.log) &
docker run --rm -i --network storm-breaker_default grafana/k6:1.2.3 run --quiet --log-output=none \
  -e DURATION=1m - < loadtest/baseline.js 2>&1 | tee "docs/results/$NAME.txt"
wait
tee -a "docs/results/$NAME.txt" < /tmp/deploy.log
