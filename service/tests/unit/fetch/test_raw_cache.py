import hashlib
import os
import time
from datetime import timedelta

from research_data.fetch.raw_cache import RawCache


def test_a_missing_key_returns_none(cache):
    assert cache.get("k", None) is None


def test_put_then_get_returns_the_body(cache):
    cache.put("k", b"body")
    assert cache.get("k", None) == b"body"


def test_entries_older_than_max_age_are_not_returned(cache):
    cache.put("k", b"body")
    old = time.time() - timedelta(hours=25).total_seconds()
    os.utime(cache.path_for("k"), (old, old))
    assert cache.get("k", timedelta(hours=24)) is None
    assert cache.get("k", None) == b"body"


def test_entries_are_stored_under_the_sha256_of_the_key(tmp_path):
    cache = RawCache(tmp_path)
    cache.put("k", b"body")
    name = hashlib.sha256(b"k").hexdigest()
    assert (tmp_path / name).read_bytes() == b"body"
