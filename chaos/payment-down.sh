#!/usr/bin/env bash
# Stop the payment provider, send checkout traffic and watch the alerts.
set -u
cd "$(dirname "$0")/.."
T=""
trap 'kill $T 2>/dev/null; docker compose start payment-mock' EXIT

docker compose stop payment-mock
while true; do
  curl -s -m 10 -o /dev/null -X POST localhost:8090/orders \
    -H 'Content-Type: application/json' -d '{"product_id":1,"quantity":1}'
  sleep 0.5
done &
T=$!

for i in $(seq 1 12); do
  sleep 10
  up=$(curl -sG localhost:9095/api/v1/query --data-urlencode 'query=up{job="payment-mock"}' |
    python3 -c 'import sys,json; r=json.load(sys.stdin)["data"]["result"]; print(r[0]["value"][1] if r else "none")')
  firing=$(curl -s localhost:9096/api/v2/alerts |
    python3 -c 'import sys,json; print(sorted(a["labels"]["alertname"] for a in json.load(sys.stdin)))')
  echo "$((i*10))s up=$up firing=$firing"
done
