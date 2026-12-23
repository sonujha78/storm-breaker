#!/usr/bin/env bash
# Add 5s latency to the payment provider and run the standard load test.
# Usage: chaos/slow-payment.sh <result-name>
set -u
cd "$(dirname "$0")/.."
API=http://localhost:8474/proxies/payment/toxics
trap 'curl -s -X DELETE "$API/slow"; echo "latency removed"' EXIT
curl -fsS -X POST "$API" \
  -d '{"name":"slow","type":"latency","attributes":{"latency":5000}}' || exit 1
echo
./loadtest/run.sh "$1"
