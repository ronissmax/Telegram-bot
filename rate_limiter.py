"""
In-memory rate limiter for the Truth or Dare Bot.
Prevents spam by limiting how many actions a user can perform per window.
"""

from __future__ import annotations

import time
import logging
from collections import defaultdict, deque

from config import RATE_LIMIT_MESSAGES, RATE_LIMIT_WINDOW

logger = logging.getLogger(__name__)


class RateLimiter:
    """
    Sliding-window rate limiter.

    Tracks per-user message timestamps in a deque.  If a user sends more than
    ``max_calls`` messages inside ``window_seconds``, further calls return the
    number of seconds the user must wait.
    """

    def __init__(
        self,
        max_calls: int = RATE_LIMIT_MESSAGES,
        window_seconds: int = RATE_LIMIT_WINDOW,
    ) -> None:
        self._max_calls = max_calls
        self._window = window_seconds
        # user_id -> deque of timestamps
        self._history: dict[int, deque[float]] = defaultdict(deque)

    def is_allowed(self, user_id: int) -> bool:
        """Return True if the user is within the rate limit."""
        return self.check(user_id) == 0

    def check(self, user_id: int) -> float:
        """
        Record an action for *user_id* and return 0 if allowed, or the
        number of seconds remaining until the user may act again.
        """
        now = time.monotonic()
        history = self._history[user_id]

        # Evict timestamps outside the current window
        while history and now - history[0] > self._window:
            history.popleft()

        if len(history) >= self._max_calls:
            wait = self._window - (now - history[0])
            logger.debug("Rate limited user %d — wait %.1fs", user_id, wait)
            return max(wait, 0.0)

        history.append(now)
        return 0

    def reset(self, user_id: int) -> None:
        """Manually clear the rate-limit history for *user_id* (e.g. after a ban)."""
        self._history.pop(user_id, None)

    def cleanup(self) -> None:
        """Remove stale entries to prevent unbounded memory growth."""
        now = time.monotonic()
        stale = [
            uid
            for uid, dq in self._history.items()
            if not dq or now - dq[-1] > self._window * 10
        ]
        for uid in stale:
            del self._history[uid]
        if stale:
            logger.debug("Rate limiter: evicted %d stale entries", len(stale))
