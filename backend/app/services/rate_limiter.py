from __future__ import annotations

import asyncio
import time
from collections import deque


class SlidingWindowRateLimiter:
    """Async RPM sliding-window rate limiter to avoid 429 bursts on Gemini Free Tier."""

    def __init__(self, max_requests: int = 10, window_seconds: float = 60.0, min_interval: float = 0.2):
        self.max_requests = max(1, max_requests)
        self.window_seconds = window_seconds
        self.min_interval = min_interval
        self._timestamps: deque[float] = deque()
        self._last_request: float = 0.0
        self._lock = asyncio.Lock()

    async def acquire(self) -> int:
        """Wait if necessary and return total wait time in milliseconds."""
        total_wait_ms = 0
        while True:
            async with self._lock:
                now = time.monotonic()
                while self._timestamps and (now - self._timestamps[0]) >= self.window_seconds:
                    self._timestamps.popleft()

                wait_for = 0.0
                if len(self._timestamps) >= self.max_requests:
                    wait_for = self.window_seconds - (now - self._timestamps[0]) + 0.01
                elif self._last_request > 0 and (now - self._last_request) < self.min_interval:
                    wait_for = self.min_interval - (now - self._last_request)

                if wait_for <= 0:
                    now = time.monotonic()
                    self._timestamps.append(now)
                    self._last_request = now
                    return total_wait_ms

            await asyncio.sleep(wait_for)
            total_wait_ms += int(wait_for * 1000)
