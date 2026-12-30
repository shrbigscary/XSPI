"""In-process sliding-window rate limiting.

The initial deployment target (PythonAnywhere free tier) runs exactly one web
worker, so an in-process limiter is accurate. The `RateLimiter` interface is
deliberately narrow so a Redis-backed implementation can replace it when the
platform migrates to multiple instances — see docs/ARCHITECTURE.md.
"""
from __future__ import annotations

import threading
import time
from collections import defaultdict, deque
from typing import Deque, Dict, Tuple

from fastapi import Request, status

from app.core.errors import ApiError


class RateLimiter:
    """Thread-safe sliding window counter keyed by arbitrary strings."""

    def __init__(self) -> None:
        self._hits: Dict[str, Deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()
        self._last_sweep = time.monotonic()

    def check(self, key: str, limit: int, window_seconds: int) -> bool:
        """Record a hit for `key`; return True if within `limit` per window."""
        now = time.monotonic()
        cutoff = now - window_seconds
        with self._lock:
            self._sweep(now)
            bucket = self._hits[key]
            while bucket and bucket[0] <= cutoff:
                bucket.popleft()
            if len(bucket) >= limit:
                return False
            bucket.append(now)
            return True

    def _sweep(self, now: float) -> None:
        # Opportunistic cleanup so idle keys don't accumulate memory. The web
        # worker is single-process; a sweep every ~5 minutes is plenty.
        if now - self._last_sweep < 300:
            return
        self._last_sweep = now
        stale = [k for k, v in self._hits.items() if not v or now - v[-1] > 3600]
        for k in stale:
            del self._hits[k]

    def reset(self) -> None:
        """Test helper: forget all counters."""
        with self._lock:
            self._hits.clear()


limiter = RateLimiter()


def client_ip(request: Request) -> str:
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client else "unknown"


def rate_limit(name: str, limit: int, window_seconds: int = 60):
    """FastAPI dependency factory: per-IP sliding window limit.

    Photon Cloud calls the webhook from its own servers; the per-IP limit for
    that route must be generous. All other routes are end-user facing.
    """
    def _dependency(request: Request) -> None:
        ip = client_ip(request)
        if not limiter.check(f"{name}:{ip}", limit, window_seconds):
            raise ApiError(
                status.HTTP_429_TOO_MANY_REQUESTS,
                "rate_limited",
                "Too many requests. Please retry shortly.",
                headers={"Retry-After": str(window_seconds)},
            )
    return _dependency
