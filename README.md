# Storm Breaker

A production-style incident lab that answers one question: **why does one slow component take down an entire platform, and how do we stop it?**

The system is run under load, broken on purpose, investigated with metrics, logs and traces, fixed, and tested again. All numbers below were measured on a single Ubuntu machine (12 cores, 14 GiB RAM). They are lab results, not company traffic.

## Why this project

Large systems rarely fail all at once. A payment provider becomes slow, requests wait for it, clients retry, and a small slowdown turns into a site-wide outage. An on-call engineer has to find where it started, limit the damage and stop it happening again. This project practises that work end to end.

## Architecture

```mermaid
flowchart LR
    k6["k6 load generator"] --> HAP["HAProxy"]
    HAP -->|"browse: limited slots"| SF["Storefront x2"]
    HAP -->|"checkout: own slots"| SF
    SF --> CAT["Catalog"]
    SF --> CHK["Checkout + circuit breaker"]
    CAT --> RED[("Redis")]
    CAT --> TOX["Toxiproxy"]
    TOX --> PGB["PgBouncer"]
    CHK --> PGB
    PGB --> PG[("PostgreSQL")]
    CHK --> TOX
    TOX --> PAY["Payment mock"]
```

```mermaid
flowchart LR
    APP["Services and HAProxy"] -->|metrics| PROM["Prometheus"]
    APP -->|traces| TEMPO["Tempo"]
    APP -->|container logs| ALLOY["Alloy"] --> LOKI["Loki"]
    PROM --> AM["Alertmanager"]
    PROM --> GRAF["Grafana"]
    LOKI --> GRAF
    TEMPO --> GRAF
```

## What each part does

| Component | Job |
| --- | --- |
| HAProxy | Single entry point, health checks, load balancing, load shedding |
| Storefront (2 replicas) | Public API, separate pools, bounded retries |
| Catalog | Product reads with a stampede-safe Redis cache |
| Checkout | Orders, idempotency, timeouts, circuit breaker |
| Payment mock | Stands in for an external payment provider |
| PgBouncer | Shares a small number of database connections |
| Toxiproxy | Injects latency in front of payment and catalog's database path |
| Ansible | Canary check, rolling deploy, rollback |
| GitHub Actions + Trivy | Lint, full-stack smoke test, image scan |

## Request flow

```mermaid
sequenceDiagram
    participant C as Client
    participant H as HAProxy
    participant S as Storefront
    participant O as Checkout
    participant D as PostgreSQL
    participant P as Payment
    C->>H: POST /orders
    H->>S: checkout backend
    S->>O: request with Idempotency-Key
    O->>D: save order as pending
    O->>P: charge (2 s timeout)
    P-->>O: approved
    O->>D: mark as paid
    O-->>C: 201 paid
```

## Run it

Needs Docker with Compose, Python 3 and `curl`.

```bash
git clone https://github.com/sonujha78/storm-breaker.git
cd storm-breaker
echo "POSTGRES_PASSWORD=$(openssl rand -hex 16)" > .env
docker compose up -d --build --wait
curl localhost:8090/products/1
```

| Tool | Address |
| --- | --- |
| API (HAProxy) | http://localhost:8090 |
| HAProxy stats | http://localhost:8404 |
| Grafana dashboard | http://localhost:3005/d/storm-breaker |
| Prometheus | http://localhost:9095 |
| Alertmanager | http://localhost:9096 |

## How it was built, step by step

1. Repository structure and MIT license.
2. Payment mock, PostgreSQL, Redis, catalog, checkout and storefront.
3. HAProxy at the edge and PgBouncer in front of the database.
4. CI: lint, start the stack, smoke test, scan images.
5. Observability: metrics, dashboard, alerts, logs and traces.
6. k6 baseline: 40 browse and 10 checkout requests per second, 0% errors, p95 56 ms and 73 ms.
7. Six incidents, each reproduced, fixed and tested again.

Some weaknesses (30 s timeouts, a shared pool, immediate retries, a simple cache) were left in on purpose so the incidents could expose them. Others, such as CPU limits that were too low, were found only by testing.

## Incidents

```mermaid
flowchart LR
    A["Baseline"] --> B["Inject failure"] --> C["Measure"] --> D["Find root cause"] --> E["Fix"] --> F["Test again"] --> G["Postmortem"]
```

| # | Incident | Fix | Measured result |
| --- | --- | --- | --- |
| 1 | [Slow payment provider](docs/postmortems/001-slow-dependency.md) | Separate pools, short timeouts, bulkheads | Browse errors 97.16% to 0% |
| 2 | [Retry storm](docs/postmortems/002-retry-storm.md) | Bounded retries, idempotency key, more CPU | Retry multiplier 1.57x to 1.0x, browse p95 9.48 s to 55 ms |
| 3 | [Unhealthy dependency](docs/postmortems/003-dependency-outage.md) | Circuit breaker with fallback | Checkout p95 2.07 s to 35 ms (still rejected while provider is down) |
| 4 | [Cache stampede](docs/postmortems/004-cache-stampede.md) | Single flight, stale-while-revalidate, replicas | Database reads 400 to about 11, p95 still varies |
| 5 | [20x traffic surge](docs/postmortems/005-traffic-surge.md) | Load shedding, checkout isolation | Checkout p95 3.97 s to 129 ms, about 70% of browse shed |
| 6 | [Bad release](docs/postmortems/006-bad-release.md) | Canary, rolling deploy, rollback | Browse errors 74.72% to 0% |

With all fixes in place, a one-minute run at baseline load during a rejected deploy showed 0% errors, browse p95 20 ms and checkout p95 64 ms.

One alerting problem was also found: Prometheus evaluated rules only once a minute by default. Setting a 5 s interval cut `ServiceDown` detection from 110 s to 40 s.

## Reproduce the failure conditions

The scripts run against the current, fixed code. The "before" numbers were measured on earlier commits.

```bash
chaos/slow-payment.sh my-run      # incidents 1 and 3
chaos/retry-storm.sh my-run       # incident 2
chaos/cache-stampede.sh my-run    # incident 4
chaos/traffic-surge.sh my-run     # incident 5
chaos/payment-down.sh             # alert test
```

Incident 6:

```bash
python3 -m venv .venv && .venv/bin/pip install "ansible-core>=2.19,<2.20"
docker build -t storm-breaker-storefront:bad -f chaos/bad-release.Dockerfile chaos
chaos/bad-release.sh my-run .venv/bin/ansible-playbook ansible/deploy.yml -e tag=bad
```

The deploy is expected to fail and the old version keeps serving.

## Limitations

- Everything, including the load generator, runs on one machine.
- Most results come from a single run.
- In incident 4, three identical final runs gave p95 of 140 ms, 281 ms and 1.14 s. The cause is not known.
- Circuit breaker state is per process.
- Orders marked `payment_unknown` are not reconciled.
- Rollback after traffic has shifted was not exercised.
- Grafana allows anonymous viewing and Alloy reads the Docker socket. Both are for local use only.

## License

MIT
