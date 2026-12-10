"""Cost and abuse guard for the public, judge-facing demo.

Exposing a paid model on a public URL is only defensible with a hard cap. This
guard enforces, per client, a limited number of real model calls in a rolling
window plus a global daily ceiling, and fails closed once exhausted.

It is deliberately in-process and simple. That is honest for a single-instance
demo: it is NOT a distributed rate limiter and does not survive a multi-instance
deployment. Documented as a limitation; do not present it as a spend guarantee.
"""
import os
import threading
import time
import uuid
from collections import defaultdict, deque


def _int_env(name, default):
    try:
        return int(os.getenv(name, default))
    except (TypeError, ValueError):
        return default


class ModelCallGuard:
    """Per-client rolling window + global daily ceiling on paid model calls."""

    def __init__(self, per_client=None, window_seconds=None, daily_total=None):
        self.per_client = per_client if per_client is not None else _int_env("FLEETMEDIC_MAX_MODEL_CALLS_PER_CLIENT", 5)
        self.window = window_seconds if window_seconds is not None else _int_env("FLEETMEDIC_MODEL_WINDOW_SECONDS", 3600)
        self.daily_total = daily_total if daily_total is not None else _int_env("FLEETMEDIC_MAX_MODEL_CALLS_PER_DAY", 300)
        self._lock = threading.Lock()
        self._by_client = defaultdict(deque)
        self._day_key = None
        self._day_count = 0
        self._resets = deque()

    def _today(self):
        return time.strftime("%Y-%m-%d", time.gmtime())

    def check(self, client_id):
        """Return (allowed, reason). Never raises."""
        key = client_id or "anonymous"
        now = time.time()
        with self._lock:
            today = self._today()
            if today != self._day_key:
                self._day_key = today
                self._day_count = 0

            if self._day_count >= self.daily_total:
                return False, "Daily demo budget for model calls is exhausted; try again tomorrow (UTC)."

            window = self._by_client[key]
            while window and now - window[0] > self.window:
                window.popleft()
            if len(window) >= self.per_client:
                wait = int(self.window - (now - window[0]))
                return False, (
                    f"Rate limit: {self.per_client} real model diagnoses per {self.window // 60} minutes. "
                    f"Try again in about {max(wait, 1) // 60 + 1} min."
                )

            window.append(now)
            self._day_count += 1
            return True, ""

    def note_reset(self, now=None):
        """Record that the shared demo data was reset.

        Used to warn a judge whose browser still holds a stale incident ID.
        Bounded so it cannot grow without limit.
        """
        with self._lock:
            self._resets.append(now if now is not None else time.time())
            while len(self._resets) > 500:
                self._resets.popleft()

    def last_reset(self):
        with self._lock:
            return self._resets[-1] if self._resets else None

    def stats(self):
        with self._lock:
            return {
                "per_client_limit": self.per_client,
                "window_seconds": self.window,
                "daily_limit": self.daily_total,
                "used_today": self._day_count,
            }


def client_key(request):
    """Best-effort client identity for rate limiting.

    Uses the platform's forwarded client IP. A determined caller can influence
    this, which is why the global daily ceiling exists as the real backstop.
    """
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client else "anonymous"
