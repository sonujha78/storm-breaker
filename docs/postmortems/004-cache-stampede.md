# Incident 4: Cache stampede on a hot product

## Trigger
300 ms database latency, 5 s cache TTL, 200 requests per second on one product.

## Results
| Metric | Before | After |
| --- | --- | --- |
| Database reads in 60 s | 400 | 10-11 |
| Errors | 5.46% | 0.00% |
| p95 (three runs) | 6.18 s | 140 ms, 281 ms, 1.14 s |

## Root cause
- Every request that found the key expired read the database.
- Catalog was limited to 0.5 CPU and storefront ran as a single process.

## Fix
- Single-flight reads, stale-while-revalidate and TTL jitter.
- Catalog CPU limit 1.5 and two storefront replicas behind HAProxy.
- Storefront catalog timeout 2 s (1 s caused 41 responses with 504).

## Still open
p95 varies widely between identical runs and met the 200 ms target in only
one of the three. The cause has not been found.
