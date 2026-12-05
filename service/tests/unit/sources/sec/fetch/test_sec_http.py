import os
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta

import pytest
import requests
import responses

from solidus.sources.sec.fetch.http import RateLimiter, SecHttp
from solidus.collection.ports.sources import SecUnavailable

URL = "https://data.sec.gov/submissions/CIK0000320187.json"


def age_entry(cache, key, hours):
    old = time.time() - timedelta(hours=hours).total_seconds()
    os.utime(cache.path_for(key), (old, old))


class FakeClock:
    def __init__(self):
        self.now = 0.0

    def __call__(self):
        return self.now

    def sleep(self, seconds):
        self.now += seconds


def test_every_request_carries_the_user_agent(http):
    responses.get(URL, body=b"{}")
    http.get(URL, max_age=None)
    assert responses.calls[0].request.headers["User-Agent"] == "Test Agent test@example.com"


def test_every_request_has_a_30_second_timeout(http):
    responses.get(URL, body=b"{}")
    http.get(URL, max_age=None)
    assert responses.calls[0].request.req_kwargs["timeout"] == 30


def test_a_cached_filing_file_is_not_fetched_twice(http):
    responses.get(URL, body=b"x")
    assert http.get(URL, max_age=None) == http.get(URL, max_age=None) == b"x"
    assert len(responses.calls) == 1


def test_expired_entries_are_refetched(http, cache):
    cache.put(URL, b"old")
    age_entry(cache, URL, hours=25)
    responses.get(URL, body=b"new")
    assert http.get(URL, max_age=timedelta(hours=24)) == b"new"


def test_a_cached_response_does_not_use_a_rate_limit_slot(cache):
    clock = FakeClock()
    http = SecHttp("UA", cache, max_per_second=1, sleep=clock.sleep, clock=clock)
    responses.get(URL, body=b"x")
    http.get(URL, max_age=None)
    before = clock.now
    http.get(URL, max_age=None)
    assert clock.now == before


def test_403_fails_at_once(http):
    responses.get(URL, status=403)
    with pytest.raises(SecUnavailable) as error:
        http.get(URL, max_age=None)
    assert error.value.status == 403
    assert error.value.url == URL
    assert str(error.value) == f"SEC returned 403 for {URL}"
    assert len(responses.calls) == 1


def test_404_fails_at_once(http):
    responses.get(URL, status=404)
    with pytest.raises(SecUnavailable) as error:
        http.get(URL, max_age=None)
    assert error.value.status == 404
    assert len(responses.calls) == 1


def test_a_429_is_retried_and_can_succeed(http, sleeps):
    responses.get(URL, status=429)
    responses.get(URL, body=b"ok")
    assert http.get(URL, max_age=None) == b"ok"
    assert len(responses.calls) == 2
    assert sleeps == [1]


def test_three_429s_raise_after_three_requests(http, sleeps):
    responses.get(URL, status=429)
    with pytest.raises(SecUnavailable) as error:
        http.get(URL, max_age=None)
    assert error.value.status == 429
    assert len(responses.calls) == 3
    assert sleeps == [1, 2]


def test_a_5xx_is_retried(http):
    responses.get(URL, status=503)
    responses.get(URL, body=b"ok")
    assert http.get(URL, max_age=None) == b"ok"
    assert len(responses.calls) == 2


class LaggardClock:
    """A clock that threads share. Its first reader is held with the time it read until
    another thread is admitted a second later; then the others wait until it is admitted."""

    HOLD_SECONDS = 0.5

    def __init__(self):
        self.now = 0.0
        self._state = threading.Condition()
        self._seen = threading.local()
        self._laggard = None
        self._laggard_admitted = False
        self._admitted_a_second_later = False

    def __call__(self):
        with self._state:
            self._seen.value = self.now
            if self._laggard is None:
                self._laggard = threading.get_ident()
                self._state.wait_for(lambda: self._admitted_a_second_later, self.HOLD_SECONDS)
                return self._seen.value
            if self._admitted_a_second_later and not self._laggard_admitted:
                self._state.wait_for(lambda: self._laggard_admitted, self.HOLD_SECONDS)
                self._seen.value = self.now
            return self._seen.value

    def sleep(self, seconds):
        with self._state:
            self.now += seconds

    def record_admission(self):
        with self._state:
            admitted_at = self._seen.value
            if threading.get_ident() == self._laggard:
                self._laggard_admitted = True
            elif admitted_at >= 1.0:
                self._admitted_a_second_later = True
            self._state.notify_all()
            return admitted_at


def test_the_rate_limiter_holds_its_limit_when_threads_fetch_at_once():
    clock = LaggardClock()
    limiter = RateLimiter(max_per_second=5, clock=clock, sleep=clock.sleep)
    stamps = []
    stamps_lock = threading.Lock()

    def fetch_ten_times():
        for _ in range(10):
            limiter.acquire()
            admitted_at = clock.record_admission()
            with stamps_lock:
                stamps.append(admitted_at)

    with ThreadPoolExecutor(max_workers=4) as pool:
        futures = [pool.submit(fetch_ten_times) for _ in range(4)]
        for future in futures:
            future.result()
    assert len(stamps) == 40
    for start in stamps:
        assert sum(1 for t in stamps if start <= t < start + 1.0) <= 5


def test_the_rate_limiter_never_allows_more_than_the_limit_in_one_second():
    clock = FakeClock()
    limiter = RateLimiter(max_per_second=5, clock=clock, sleep=clock.sleep)
    stamps = []
    for _ in range(23):
        limiter.acquire()
        stamps.append(clock.now)
    for i, start in enumerate(stamps):
        assert sum(1 for t in stamps[i:] if t - start < 1.0) <= 5
    assert stamps[-1] > 3.0


def test_a_connection_error_is_retried_and_can_succeed(http, sleeps):
    responses.get(URL, body=requests.ConnectionError("down"))
    responses.get(URL, body=b"ok")
    assert http.get(URL, max_age=None) == b"ok"
    assert len(responses.calls) == 2
    assert sleeps == [1]


def test_three_network_failures_raise_unavailable_and_cache_nothing(http, sleeps):
    responses.get(URL, body=requests.Timeout("slow"))
    with pytest.raises(SecUnavailable) as error:
        http.get(URL, max_age=None)
    assert error.value.status == 0
    assert error.value.url == URL
    assert str(error.value) == f"SEC could not be reached for {URL}"
    assert isinstance(error.value.__cause__, requests.Timeout)
    assert len(responses.calls) == 3
    assert sleeps == [1, 2]

    responses.replace(responses.GET, URL, body=b"ok")
    assert http.get(URL, max_age=None) == b"ok"
    assert len(responses.calls) == 4


def test_any_request_failure_is_retried_and_surfaces_as_unavailable(http, sleeps):
    responses.get(URL, body=requests.exceptions.ChunkedEncodingError("cut off"))
    with pytest.raises(SecUnavailable) as error:
        http.get(URL, max_age=None)
    assert error.value.status == 0
    assert isinstance(error.value.__cause__, requests.exceptions.ChunkedEncodingError)
    assert len(responses.calls) == 3
    assert sleeps == [1, 2]
