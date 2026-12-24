# Incident 5: Flash sale traffic surge

## Trigger
Browse traffic raised from 40 to 800 requests per second, checkout kept at 10.

## Results (one run each)
| Metric | Before | After |
| --- | --- | --- |
| Checkout p95 | 3.97 s | 129 ms |
| Checkout errors | 0.00% | 0.00% |
| Browse p95 (all responses) | 8.44 s | 154 ms |
| Accepted requests p95 | 7.83 s | 192 ms |
| Browse requests rejected | 2.06% failed | 69.61% shed |

## Root cause
Traffic was far above capacity and checkout waited in the same queue as browsing.

## Fix
- Separate HAProxy backend and connection slots for checkout.
- Browse concurrency limit, 50 ms queue timeout and 503 when the queue is full.

## Trade-off
Most browse requests are rejected during the surge. This protects checkout;
it does not add capacity.
