import time
from collections import deque
from collections.abc import Callable
from datetime import timedelta

import requests

from research_data.fetch.raw_cache import RawCache

REQUEST_TIMEOUT_SECONDS = 30
MAX_ATTEMPTS = 3
FAIL_AT_ONCE = {403, 404}


class SecUnavailable(Exception):
    def __init__(self, status: int, url: str) -> None:
        super().__init__(
            f"SEC could not be reached for {url}" if status == 0 else f"SEC returned {status} for {url}"
        )
        self.status = status
        self.url = url


class RateLimiter:
    """Sliding window: max_per_second calls per rolling 1-second window."""

    def __init__(
        self,
        max_per_second: int,
        clock: Callable[[], float] = time.monotonic,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        self.max_per_second = max_per_second
        self._clock = clock
        self._sleep = sleep
        self._calls: deque[float] = deque()

    def acquire(self) -> None:
        while True:
            now = self._clock()
            while self._calls and now - self._calls[0] >= 1.0:
                self._calls.popleft()
            if len(self._calls) < self.max_per_second:
                self._calls.append(now)
                return
            wait = 1.0 - (now - self._calls[0])
            if wait > 0:
                self._sleep(wait)


class SecHttp:
    def __init__(
        self,
        user_agent: str,
        cache: RawCache,
        max_per_second: int = 5,
        sleep: Callable[[float], None] = time.sleep,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._user_agent = user_agent
        self._cache = cache
        self._sleep = sleep
        self._limiter = RateLimiter(max_per_second, clock, sleep)
        self._session = requests.Session()

    def get(self, url: str, max_age: timedelta | None) -> bytes:
        cached = self._cache.get(url, max_age)
        if cached is not None:
            return cached
        body = self._fetch(url)
        self._cache.put(url, body)
        return body

    def _fetch(self, url: str) -> bytes:
        for attempt in range(1, MAX_ATTEMPTS + 1):
            self._limiter.acquire()
            try:
                response = self._session.get(
                    url,
                    headers={"User-Agent": self._user_agent},
                    timeout=REQUEST_TIMEOUT_SECONDS,
                )
            except (requests.ConnectionError, requests.Timeout) as network_error:
                if attempt == MAX_ATTEMPTS:
                    raise SecUnavailable(0, url) from network_error
                self._sleep(2 ** (attempt - 1))
                continue
            status = response.status_code
            if status < 400:
                return response.content
            retryable = status not in FAIL_AT_ONCE and (status == 429 or status >= 500)
            if not retryable or attempt == MAX_ATTEMPTS:
                raise SecUnavailable(status, url)
            self._sleep(2 ** (attempt - 1))
        raise AssertionError("unreachable")
