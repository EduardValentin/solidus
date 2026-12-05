import hashlib
import os
import stat
import time
from datetime import timedelta

import pytest

from solidus.sources.sec.fetch.cache import RawCache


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


def test_an_interrupted_write_leaves_the_previous_entry_and_no_partial_file(cache, monkeypatch):
    cache.put("k", b"old")

    def interrupted(source, target):
        raise OSError("disk full")

    monkeypatch.setattr("solidus.sources.sec.fetch.cache.os.replace", interrupted)
    with pytest.raises(OSError):
        cache.put("k", b"new")
    assert cache.get("k", None) == b"old"
    assert [path.name for path in cache.path_for("k").parent.iterdir()] == [cache.path_for("k").name]


def test_a_failed_write_leaves_no_temporary_file(cache):
    cache.put("k", b"old")
    with pytest.raises(TypeError):
        cache.put("k", "text is not bytes")
    assert cache.get("k", None) == b"old"
    assert [path.name for path in cache.path_for("k").parent.iterdir()] == [cache.path_for("k").name]


def test_cache_files_are_readable_by_others(cache):
    cache.put("k", b"body")
    assert stat.S_IMODE(cache.path_for("k").stat().st_mode) == 0o644
