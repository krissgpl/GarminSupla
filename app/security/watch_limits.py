"""Process-local rolling windows. Never key buckets by unverified client input."""
from collections import deque
from math import ceil
from threading import Lock
from time import monotonic

from fastapi import HTTPException


class WatchLimits:
    limits = {"me": 30, "metadata": 30, "config": 60, "action": 60}

    def __init__(self, clock=monotonic, capacity=4096, preauth=1200):
        self.clock = clock
        self.capacity = capacity
        self.preauth = preauth
        self.lock = Lock()
        self.windows = {}
        self.last_sweep = float("-inf")

    @staticmethod
    def reject(seconds):
        raise HTTPException(
            status_code=429,
            detail="Watch request limit reached.",
            headers={"Retry-After": str(max(1, ceil(seconds)))},
        )

    def check(self, endpoint, watch_id=None):
        limit = self.preauth if watch_id is None else self.limits[endpoint]
        key = (endpoint, watch_id)
        with self.lock:
            now = self.clock()
            if now - self.last_sweep >= 1:
                self.windows = {
                    k: q for k, q in self.windows.items()
                    if q and q[-1] > now - 60
                }
                self.last_sweep = now
            if key not in self.windows and len(self.windows) >= self.capacity:
                self.reject(1)
            q = self.windows.setdefault(key, deque())
            while q and q[0] <= now - 60:
                q.popleft()
            if len(q) >= limit:
                self.reject(q[0] + 60 - now)
            q.append(now)


watch_limits = WatchLimits()
