# Alert runbook

| Alert | Check first | Action |
| --- | --- | --- |
| ServiceDown | `docker compose ps`, then `docker compose logs <service>` | `docker compose up -d <service>` |
| CheckoutHighErrorRatio | Checkout logs and traces: payment or database? | Follow PaymentCircuitOpen if payment is failing |
| CheckoutHighLatency | Slow span in Tempo, CPU with `docker stats` | Fix the slow dependency or the saturated service |
| BrowseHighLatency | Storefront and catalog CPU, cache and database reads | Check CPU limits and replicas, then the database |
| PaymentCircuitOpen | Payment provider health and latency | Wait for recovery; the breaker probes every 10 s. Review `payment_unknown` orders |

After recovery, confirm the alert has cleared and write down what happened.
