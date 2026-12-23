import time

from prometheus_client import Gauge

OPEN = Gauge("circuit_breaker_open", "1 when the payment circuit is open")


class CircuitBreaker:
    def __init__(self, max_failures: int = 5, reset_after: float = 10.0):
        self.max_failures = max_failures
        self.reset_after = reset_after
        self.failures = 0
        self.opened_at = None
        self.probing = False

    def rejecting(self) -> bool:
        if self.opened_at is None:
            return False
        return self.probing or time.monotonic() - self.opened_at < self.reset_after

    def allow(self) -> bool:
        if self.rejecting():
            return False
        if self.opened_at is not None:
            self.probing = True  # half-open: a single test request
        return True

    def success(self):
        self.failures, self.opened_at, self.probing = 0, None, False
        OPEN.set(0)

    def failure(self):
        self.failures += 1
        if self.probing or self.failures >= self.max_failures:
            self.opened_at, self.probing = time.monotonic(), False
            OPEN.set(1)
