"""In-memory rate limiter for API usage control.

Simple sliding window per key. Resets on restart (fine for single-process deployment).
For production with multiple workers, use Redis instead.
"""
import time
from collections import defaultdict


class RateLimiter:
    """Sliding-window rate limiter."""

    def __init__(self, max_requests: int, window_seconds: int):
        self.max_requests = max_requests
        self.window = window_seconds
        self._buckets: dict[str, list[float]] = defaultdict(list)

    def check(self, key: str) -> bool:
        """Check if request is allowed. Returns True if within limit."""
        now = time.time()
        cutoff = now - self.window
        self._buckets[key] = [t for t in self._buckets[key] if t > cutoff]
        if len(self._buckets[key]) >= self.max_requests:
            return False
        self._buckets[key].append(now)
        return True


# Per-user: 20 requests per hour
user_limiter = RateLimiter(max_requests=20, window_seconds=3600)

# Global: 50 requests per 5 minutes
global_limiter = RateLimiter(max_requests=50, window_seconds=300)
