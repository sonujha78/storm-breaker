# Incident 6: Bad release reached production

## Trigger
A release with a wrong catalog address. `/health` still passed.

## Results (40 browse + 10 checkout requests per second)
| Metric | Direct deploy | Ansible deploy |
| --- | --- | --- |
| Browse errors | 74.72% | 0.00% |
| Deploy exit code | 0 | 2 (rejected) |

A good release (v2) rolled out with 0% errors. Some requests took up to 3 s
during the rollout.

## Root cause
The deploy replaced all replicas at once and nothing tested real requests.

## Fix
- Canary without traffic, smoke tested with a real product request.
- Replicas replaced one at a time; previous version restored on failure.

## Limits
The test rejected the release at the canary stage. A failure after traffic
shifts was not exercised. The smoke test covers one read path only.
