#!/usr/bin/env bash
# Run the slow-payment test and count how many order rows it created.
# Usage: chaos/retry-storm.sh <result-name>
set -u
cd "$(dirname "$0")/.."
sql() { docker compose exec -T postgres psql -U shop -d shop -tAc "$1"; }

START=$(sql "SELECT now()")
./chaos/slow-payment.sh "$1"
sleep 10
echo "order rows created: $(sql "SELECT count(*) FROM orders WHERE created_at >= '$START'")" |
  tee -a "docs/results/$1.txt"
