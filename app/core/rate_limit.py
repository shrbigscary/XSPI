"""In-process rate limiting.

Token-bucket limiter keyed by (client IP, route class). Intentionally
in-memory: the initial deployment target (PythonAnywhere free tier) runs a
single web worker and forbids external services such as Redis. When migrating
to multiple instances, swap this module for a shared-store implementation —
the public API (check_and_consume) stays the same.
"""

from __future__ import annotations

import threading
import time
from collections import defaultdict, deque
from typing import Dict, Tuple

from app.core.config import settings


class _SlidingWindowLimiter:
    """Thread-safe sliding-window counter: max N events per window seconds."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._hits: Dict[Tuple[str, str], deque] = defaultdict(deque)

    def check_and_consume(self, key: Tuple[str, str], limit: int, window: float = 60.0) -> Tuple[bool, float]:
        """Return (allowed, retry_after_seconds)."""
        now = time.monotonic()
        with self._lock:
            bucket = self._hits[key]
            while bucket and bucket[0] <= now - window:
                bucket.popleft()
            if len(bucket) >= limit:
                retry_after = window - (now - bucket[0])
                return False, max(retry_after, 1.0)
            bucket.append(now)
            # Opportunistic cleanup to bound memory.
            if len(self._hits) > 50_000:
                for k in [k for k, v in self._hits.items() if not v][:25_000]:
                    del self._hits[k]
            return True, 0.0


limiter = _SlidingWindowLimiter()


def check_rate_limit(client_ip: str, route_class: str) -> None:
    """Raise RateLimitedError if the caller exceeded its window budget."""
    if not settings.rate_limit_enabled:
        return
    limits = {
        "auth": settings.rate_limit_auth_per_minute,
        "game_auth": settings.rate_limit_auth_per_minute * 3,
        "api": settings.rate_limit_requests_per_minute,
    }
    limit = limits.get(route_class, settings.rate_limit_requests_per_minute)
    allowed, retry_after = limiter.check_and_consume((client_ip, route_class), limit)
    if not allowed:
        from app.core.errors import RateLimitedError

        raise RateLimitedError(
            "Too many requests — please retry shortly.", retry_after=int(retry_after) + 1
        )
