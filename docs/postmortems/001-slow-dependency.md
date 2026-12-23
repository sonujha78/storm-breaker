# Incident 1: Slow payment provider took down browsing

## Trigger
5 s latency injected between checkout and the payment provider (Toxiproxy).

## Impact (load test: 40 browse + 10 checkout requests per second)
| Metric | Before fix | After fix |
| --- | --- | --- |
| Browse errors | 97.16% | 0.00% |
| Browse p95 | 10 s | 78 ms |
| Checkout errors | 98.21% | 100.00% |
| Checkout p95 | 10 s | 6.11 s |

## Root cause
- Browse and checkout shared one 20-connection pool in the storefront.
- Timeouts were 30 s, so slow calls held their slots.
- Checkout kept a database connection open while waiting for the provider.

## Fix
- Separate connection pools for catalog and checkout.
- Short timeouts and concurrency limits (bulkheads) that reject quickly.
- Database connection released before calling the provider.
- Timed-out charges are marked `payment_unknown`, not failed.

## Still open
- Checkout cannot succeed while the provider is slower than the 2 s timeout.
- The storefront retries timeouts, which raises checkout latency and can
  create duplicate orders. Addressed in Incident 2.

## Reproduce
`chaos/slow-payment.sh <result-name>`
