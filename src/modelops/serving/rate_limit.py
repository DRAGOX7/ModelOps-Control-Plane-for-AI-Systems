from __future__ import annotations

import time
from collections import defaultdict, deque
from dataclasses import dataclass, field

from modelops.serving.errors import rate_limit_exceeded_error


@dataclass
class InMemoryRateLimiter:
    buckets: dict[str, deque[float]] = field(default_factory=lambda: defaultdict(deque))

    def check(self, key: str, *, limit: int, window_seconds: int) -> None:
        now = time.monotonic()
        bucket = self.buckets[key]
        window_start = now - window_seconds

        while bucket and bucket[0] <= window_start:
            bucket.popleft()

        if len(bucket) >= limit:
            raise rate_limit_exceeded_error(limit=limit, window_seconds=window_seconds)

        bucket.append(now)

    def reset(self) -> None:
        self.buckets.clear()


rate_limiter = InMemoryRateLimiter()
