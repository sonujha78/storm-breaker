# Incident 2: Retry storm on checkout

## Trigger
5 s latency on the payment provider while the storefront retried failed calls.

## Impact and results (40 browse + 10 checkout requests per second)
| Metric | Before | Retry fix | Retry fix + CPU 1.5 |
| --- | --- | --- | --- |
| Browse p95 | 9.48 s | 9.29 s | 55 ms |
| Browse errors | 4.12% | 4.10% | 0.00% |
| Checkout p95 | 9.74 s | 4.83 s | 2.07 s |
| Checkout requests per storefront order | 1.57 | 1.00 | not measured |

## Root cause
- Immediate retries, including for non-idempotent order requests.
- Storefront CPU limit of 0.5 core was saturated, which also slowed browsing.

## Fix
- Orders are retried only if the request never reached checkout.
- Jittered exponential backoff and a retry budget of about 10%.
- Idempotency key: the same key maps to the same order.
- Storefront CPU limit raised to 1.5.

## Still open
- Checkout still fails while the provider is slow, and every request waits
  about 2 s before failing. Addressed in Incident 3.

## Reproduce
`chaos/retry-storm.sh <result-name>`
