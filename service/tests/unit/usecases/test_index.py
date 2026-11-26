import json
from contextlib import closing
from datetime import UTC, datetime

from research_data.domain.records import Company
from research_data.usecases.index import update_index


def _tickers_json(context) -> dict:
    return json.loads((context.workspace / "tickers.json").read_text())


def _index_md(context) -> str:
    return (context.workspace / "INDEX.md").read_text()


def test_the_index_lists_each_researched_ticker_from_its_database(sqlite_collected_mini):
    answer = update_index(sqlite_collected_mini)

    assert answer == {"tickers": ["MINI"], "written": ["tickers.json", "INDEX.md"], "skipped": []}
    with closing(sqlite_collected_mini.read_store("MINI")) as store:
        subject = store.rows("companies")[0]
    assert _tickers_json(sqlite_collected_mini) == {"schema_version": 2, "tickers": {"MINI": {
        "company": subject["name"], "sec_identifier": subject["cik"], "latest_period_end": "2025-12-31",
        "collected": "2026-11-19", "peers": [], "reports": []}}}
    index = _index_md(sqlite_collected_mini)
    assert index.startswith("# Research index\n")
    assert "must not be edited by hand" in index
    assert "| Ticker | Company | Latest period | Collected | Peers | Reports |" in index
    assert "[MINI](tickers/MINI/)" in index
    assert index.endswith("\n") and not index.endswith("\n\n")


def test_reports_and_peers_are_listed(sqlite_collected_mini):
    folder = sqlite_collected_mini.workspace / "tickers" / "MINI"
    (folder / "earnings-calls").mkdir()
    (folder / "financials.md").write_text("# Financials\n")
    (folder / "earnings-calls" / "q1.md").write_text("# Q1\n")
    (folder / ".raw").mkdir()
    (folder / ".raw" / "scratch.md").write_text("scratch\n")
    (folder / "earnings-calls" / ".Raw").mkdir()
    (folder / "earnings-calls" / ".Raw" / "other.md").write_text("scratch\n")
    with closing(sqlite_collected_mini.store("MINI")) as store:
        store.upsert_company(Company("ZED", "0000000002", "Zed", "--12-31"), "peer", datetime(2026, 11, 19, tzinfo=UTC))
        store.upsert_company(Company("ABC", "0000000003", "Abc", "--12-31"), "peer", datetime(2026, 11, 19, tzinfo=UTC))

    update_index(sqlite_collected_mini)

    entry = _tickers_json(sqlite_collected_mini)["tickers"]["MINI"]
    assert entry["peers"] == ["ABC", "ZED"]
    assert entry["reports"] == ["earnings-calls/q1.md", "financials.md"]
    assert "financials.md" in _index_md(sqlite_collected_mini)


def test_a_folder_without_a_database_is_ignored(sqlite_collected_mini):
    (sqlite_collected_mini.workspace / "tickers" / "EMPTY").mkdir()

    answer = update_index(sqlite_collected_mini)

    assert answer["tickers"] == ["MINI"]
    assert answer["skipped"] == []


def test_a_file_that_is_not_a_database_is_skipped_and_named(sqlite_collected_mini):
    folder = sqlite_collected_mini.workspace / "tickers" / "BAD"
    folder.mkdir()
    (folder / "BAD.sqlite").write_text("this is not a database, but long enough to be read as one" * 10)

    answer = update_index(sqlite_collected_mini)

    assert answer["tickers"] == ["MINI"]
    assert answer["skipped"] == ["BAD"]
    assert list(_tickers_json(sqlite_collected_mini)["tickers"]) == ["MINI"]


def test_a_database_without_its_subject_is_skipped_and_named(sqlite_collected_mini):
    with closing(sqlite_collected_mini.store("PEER")) as store:
        store.upsert_company(Company("ZED", "0000000002", "Zed", "--12-31"), "peer", datetime(2026, 11, 19, tzinfo=UTC))

    answer = update_index(sqlite_collected_mini)

    assert answer["tickers"] == ["MINI"]
    assert answer["skipped"] == ["PEER"]
    assert list(_tickers_json(sqlite_collected_mini)["tickers"]) == ["MINI"]


def test_no_tickers_gives_an_empty_index(sqlite_context_mini):
    answer = update_index(sqlite_context_mini)

    assert answer == {"tickers": [], "written": ["tickers.json", "INDEX.md"], "skipped": []}
    assert _tickers_json(sqlite_context_mini) == {"schema_version": 2, "tickers": {}}
    assert "No company has been researched yet." in _index_md(sqlite_context_mini)
    assert "| Ticker" not in _index_md(sqlite_context_mini)


def test_running_twice_writes_the_same_bytes_and_leaves_the_files_alone(sqlite_collected_mini):
    update_index(sqlite_collected_mini)
    paths = [sqlite_collected_mini.workspace / name for name in ("tickers.json", "INDEX.md")]
    first = [path.read_bytes() for path in paths]
    modified = [path.stat().st_mtime_ns for path in paths]

    answer = update_index(sqlite_collected_mini)

    assert answer["written"] == []
    assert [path.read_bytes() for path in paths] == first
    assert [path.stat().st_mtime_ns for path in paths] == modified
