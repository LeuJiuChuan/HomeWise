import math
import threading
import time
from typing import Callable, Optional


class LoginLimiter:
    """Stops password guessing. After MAX_FAILURES wrong passwords in a row for one
    username, that username is locked for LOCK_SECONDS. Counts are kept in memory."""

    MAX_FAILURES = 5
    LOCK_SECONDS = 60

    def __init__(self, clock: Callable[[], float] = time.monotonic,
                 max_failures: Optional[int] = None, lock_seconds: Optional[int] = None):
        self._clock = clock  # tests pass a fake clock instead of waiting a minute
        self._max_failures = max_failures or self.MAX_FAILURES
        self._lock_seconds = lock_seconds or self.LOCK_SECONDS
        self._failures: dict[str, int] = {}
        self._locked_until: dict[str, float] = {}
        self._guard = threading.Lock()  # the web server handles requests on several threads

    @property
    def lock_seconds(self) -> int:
        return self._lock_seconds

    def seconds_locked(self, username: str) -> int:
        """Seconds until this username can try again (0 = not locked)."""
        key = username.lower()
        with self._guard:
            until = self._locked_until.get(key)
            if until is None:
                return 0
            left = until - self._clock()
            if left <= 0:
                self._locked_until.pop(key, None)
                return 0
            return math.ceil(left)

    def record_failure(self, username: str) -> int:
        """Count a wrong password. Returns attempts left before the lock (0 = now locked)."""
        key = username.lower()
        with self._guard:
            count = self._failures.get(key, 0) + 1
            if count >= self._max_failures:
                self._failures.pop(key, None)
                self._locked_until[key] = self._clock() + self._lock_seconds
                return 0
            self._failures[key] = count
            return self._max_failures - count

    def record_success(self, username: str) -> None:
        key = username.lower()
        with self._guard:
            self._failures.pop(key, None)
            self._locked_until.pop(key, None)
