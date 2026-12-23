# Incident 3: Unhealthy payment provider

## Trigger
5 s latency on the payment provider, above the 2 s checkout timeout.

## Results (40 browse + 10 checkout requests per second)
| Metric | Before | After |
| --- | --- | --- |
| Checkout p95 | 2.07 s | 35 ms |
| Checkout errors | 100% | 100% |
| Browse p95 | 55 ms | 65 ms |

## Root cause
Every checkout waited for the full timeout although the provider was already failing.

## Fix
- Circuit breaker: opens after 5 consecutive failures, sends one probe every 10 s.
- Fallback: immediate 503 with a clear message.
- `PaymentCircuitOpen` alert.

## Trade-off and limits
- Orders are not accepted while the circuit is open; nothing is queued.
- Breaker state is per checkout process, not shared between replicas.
