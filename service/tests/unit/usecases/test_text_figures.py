import hashlib
import sqlite3
from contextlib import closing
from datetime import UTC, datetime

import pytest

from database_states import a_writer_holding_the_lock, free_pages, leave_free_pages
from research_data.domain.records import Company
from research_data.store.sqlite_store import SCHEMA_VERSION, SqliteStore
from research_data.usecases.errors import DatabaseBusy
from research_data.usecases import text_figures
from research_data.usecases.text_figures import record_text_figure

DOCUMENT = "tickers/NKE/.raw/documents/NKE/press-release-2026-06-30.md"
GUIDANCE = "We expect full-year revenue of approximately $12.5 billion."
FINGERPRINT = hashlib.sha256(GUIDANCE.encode("utf-8")).hexdigest()
TEXT = f"""NIKE, Inc. Reports Fiscal 2026 Fourth Quarter Results

Revenues rose 3 percent to $11,697 million.
{GUIDANCE} Gross margin is expected to reach 42.5 percent.
"""


def record(context, **overrides):
    arguments = {"subject": "NKE", "ticker": "NKE", "name": "revenue_guidance", "period": "FY2027",
                 "number_as_written": "12.5", "scale": "billions", "unit": "USD", "document": DOCUMENT,
                 "passage": GUIDANCE} | overrides
    return record_text_figure(context, **arguments)


def write_document(context, text, path=DOCUMENT):
    context.files.save(path, text)


def stored_figures(context):
    with closing(context.store("NKE")) as store:
        return store.rows("text_figures", "NKE")


def refused(reason):
    return {"stored": False, "reason": reason, "value": None}


def test_a_subject_that_was_never_collected_is_refused_and_nothing_is_written(sqlite_context_mini):
    write_document(sqlite_context_mini, TEXT)

    assert record(sqlite_context_mini) == refused("NKE has not been collected")
    assert not sqlite_context_mini.database_path("NKE").exists()


def test_a_database_without_its_subject_is_refused_as_not_collected(sqlite_context_mini):
    write_document(sqlite_context_mini, TEXT)
    with closing(sqlite_context_mini.store("NKE")) as store:
        store.upsert_company(Company("ADDYY", "0000000003", "adidas", "--12-31"), "peer",
                             datetime(2026, 11, 19, tzinfo=UTC))

    assert record(sqlite_context_mini) == refused("NKE has not been collected")
    assert stored_figures(sqlite_context_mini) == []


def _collected_nke(context):
    with closing(context.store("NKE")) as store:
        store.upsert_company(Company("NKE", "0000320187", "NIKE, Inc.", "--05-31"), "subject",
                             datetime(2026, 11, 19, tzinfo=UTC))
    return context


@pytest.fixture
def collected_nke(context_mini):
    return _collected_nke(context_mini)


@pytest.fixture
def context_with_document(collected_nke):
    write_document(collected_nke, TEXT)
    return collected_nke


@pytest.fixture
def sqlite_collected_nke(sqlite_context_mini):
    return _collected_nke(sqlite_context_mini)


@pytest.fixture
def sqlite_context_with_document(sqlite_collected_nke):
    write_document(sqlite_collected_nke, TEXT)
    return sqlite_collected_nke


def test_a_quoted_figure_is_stored_with_the_value_computed_from_the_text(context_with_document):
    result = record(context_with_document, number_as_written="12.5", scale="billions", unit="USD",
                    passage="We expect full-year revenue of approximately $12.5 billion.")
    assert result == {"stored": True, "reason": None, "value": 12_500_000_000.0}


def test_a_passage_that_is_not_in_the_document_is_refused(context_with_document):
    result = record(context_with_document, number_as_written="12.5", scale="billions", unit="USD",
                    passage="We expect full-year revenue of approximately $12.5 billion next year.")
    assert result["stored"] is False and result["reason"] == "the passage is not in the document"


def test_a_number_that_is_not_in_the_passage_is_refused(context_with_document):
    result = record(context_with_document, number_as_written="13.5", scale="billions", unit="USD",
                    passage="We expect full-year revenue of approximately $12.5 billion.")
    assert result["reason"] == "13.5 does not appear in the passage"


def test_a_document_outside_the_raw_folder_is_refused(context_with_document):
    assert record(context_with_document, document="../../../etc/passwd", number_as_written="1",
                  scale="units", unit="count", passage="1")["reason"] == "the document is not under the raw folder"


def add_document_row(context, kind, url=None, saved_at=None):
    with closing(context.store("NKE")) as store:
        store.add_document("NKE", kind, "" if kind == "web" else "0000320187-26-000042", None, DOCUMENT,
                           url=url, saved_at=saved_at)


def stored_figure(document_source, passage):
    return [{"ticker": "NKE", "name": "revenue_guidance", "period": "FY2027", "value": 12_500_000_000.0,
             "unit": "USD", "document": DOCUMENT, "passage": passage, "passage_sha256": FINGERPRINT,
             **document_source}]


NO_SOURCE = {"source_url": None, "saved_at": None}
SPACED_GUIDANCE = "We expect full-year  revenue\nof approximately $12.5 billion."


def test_a_figure_from_an_sec_document_keeps_its_passage_and_a_fingerprint(sqlite_context_with_document):
    add_document_row(sqlite_context_with_document, "press_release")
    record(sqlite_context_with_document, ticker="nke", passage=SPACED_GUIDANCE)
    assert stored_figures(sqlite_context_with_document) == stored_figure(NO_SOURCE, SPACED_GUIDANCE)


def test_a_figure_from_a_web_document_keeps_a_pointer_and_never_the_words(sqlite_context_with_document):
    add_document_row(sqlite_context_with_document, "web", url="https://investor.nike.example.com/q4",
                     saved_at=datetime(2026, 11, 19, 12, 0, tzinfo=UTC))
    assert record(sqlite_context_with_document, passage=SPACED_GUIDANCE)["stored"] is True
    assert stored_figures(sqlite_context_with_document) == stored_figure(
        {"source_url": "https://investor.nike.example.com/q4", "saved_at": "2026-11-19T12:00:00+00:00"}, None)


def test_a_figure_from_a_file_with_no_document_row_keeps_no_words(sqlite_context_with_document):
    assert record(sqlite_context_with_document)["stored"] is True
    assert stored_figures(sqlite_context_with_document) == stored_figure(NO_SOURCE, None)


@pytest.mark.parametrize("overrides, reason", [
    ({"subject": "NKE!"}, "NKE! is not a valid ticker symbol"),
    ({"ticker": ""}, " is not a valid ticker symbol"),
    ({"scale": "hundreds"}, "scale must be one of units, thousands, millions, billions"),
    ({"unit": "EUR"}, "unit must be one of USD, USD per share, percent, count"),
    ({"name": "  "}, "name and period are required"),
    ({"period": ""}, "name and period are required"),
    ({"document": "tickers/NKE/notes.md"}, "the document is not under the raw folder"),
    ({"document": "tickers/AAPL/.raw/documents/AAPL/press-release.md"}, "the document is not under the raw folder"),
    ({"document": "tickers/NKE/.raw/../THESIS.md"}, "the document is not under the raw folder"),
    ({"document": "tickers/NKE/.raw/documents/NKE/missing.md"}, "the document does not exist"),
    ({"document": "tickers/NKE/.raw/documents/NKE"}, "the document does not exist"),
])
def test_each_refusal_gives_its_reason_and_stores_nothing(sqlite_context_with_document, overrides, reason):
    assert record(sqlite_context_with_document, **overrides) == refused(reason)
    assert stored_figures(sqlite_context_with_document) == []


def test_an_absolute_path_is_refused(sqlite_context_with_document):
    absolute = str(sqlite_context_with_document.workspace / DOCUMENT)
    assert record(sqlite_context_with_document, document=absolute) == refused("the document is not under the raw folder")


def test_a_symlink_that_leaves_the_raw_folder_is_refused(sqlite_context_with_document, tmp_path):
    outside = tmp_path / "outside.md"
    outside.write_text(TEXT, encoding="utf-8")
    link = sqlite_context_with_document.workspace / "tickers/NKE/.raw/documents/NKE/link.md"
    link.symlink_to(outside)
    assert record(sqlite_context_with_document, document="tickers/NKE/.raw/documents/NKE/link.md") == refused(
        "the document is not under the raw folder")


def test_a_percent_figure_is_stored_in_percent(sqlite_context_with_document):
    result = record(sqlite_context_with_document, name="gross_margin_guidance", number_as_written="42.5", scale="units",
                    unit="percent", passage="Gross margin is expected to reach 42.5 percent.")
    assert result == {"stored": True, "reason": None, "value": 42.5}
    assert stored_figures(sqlite_context_with_document)[0]["unit"] == "percent"


def test_recording_the_same_figure_again_replaces_it(sqlite_context_with_document):
    record(sqlite_context_with_document)
    record(sqlite_context_with_document, number_as_written="11,697", scale="millions",
           passage="Revenues rose 3 percent to $11,697 million.")
    figures = stored_figures(sqlite_context_with_document)
    assert [(f["name"], f["period"], f["value"]) for f in figures] == [
        ("revenue_guidance", "FY2027", 11_697_000_000.0)]


def test_a_transcript_saved_directly_under_the_raw_folder_is_accepted(collected_nke):
    write_document(collected_nke, f"Operator: Welcome. CFO: {GUIDANCE}\n", "tickers/NKE/.raw/q4-fy2026-call.txt")
    assert record(collected_nke, document="tickers/NKE/.raw/q4-fy2026-call.txt")["stored"] is True


def test_a_document_too_large_to_verify_is_refused(context_with_document, monkeypatch):
    monkeypatch.setattr(text_figures, "MAXIMUM_DOCUMENT_BYTES", 100)
    assert record(context_with_document) == refused("the document is too large to verify")


def test_the_document_is_stored_as_its_resolved_path(sqlite_context_with_document):
    record(sqlite_context_with_document, document="tickers/NKE/.raw/documents/../documents/NKE/press-release-2026-06-30.md")
    assert stored_figures(sqlite_context_with_document)[0]["document"] == DOCUMENT


@pytest.mark.parametrize("argument, value", [
    ("passage", None), ("subject", None), ("number_as_written", 12.5), ("document", None), ("scale_passage", 5)])
def test_an_argument_that_is_not_text_is_refused(sqlite_context_with_document, argument, value):
    assert record(sqlite_context_with_document, **{argument: value}) == refused(f"{argument} must be text")
    assert stored_figures(sqlite_context_with_document) == []


def test_the_file_is_compact_after_the_write(sqlite_context_with_document):
    path = sqlite_context_with_document.database_path("NKE")
    SqliteStore(path).close()
    leave_free_pages(path)
    assert record(sqlite_context_with_document)["stored"] is True
    assert free_pages(path) == 0


def test_a_stored_figure_is_reported_stored_when_compaction_is_busy(sqlite_context_with_document, short_lock_timeout,
                                                                    monkeypatch):
    compact = SqliteStore._compact

    def compact_while_locked(store):
        with a_writer_holding_the_lock(sqlite_context_with_document.database_path("NKE")):
            compact(store)

    monkeypatch.setattr(SqliteStore, "_compact", compact_while_locked)
    assert record(sqlite_context_with_document)["stored"] is True
    assert [row["value"] for row in stored_figures(sqlite_context_with_document)] == [12.5e9]


def test_a_figure_for_a_busy_database_is_refused_and_not_stored(sqlite_context_with_document, short_lock_timeout):
    path = sqlite_context_with_document.database_path("NKE")
    SqliteStore(path).close()
    with a_writer_holding_the_lock(path):
        assert record(sqlite_context_with_document) == refused(str(DatabaseBusy()))
    assert stored_figures(sqlite_context_with_document) == []


def test_a_figure_for_a_database_of_another_schema_version_is_refused_and_not_stored(sqlite_context_with_document):
    path = sqlite_context_with_document.database_path("NKE")
    SqliteStore(path).close()
    with sqlite3.connect(path) as connection:
        connection.execute("UPDATE schema_version SET version = ?", (SCHEMA_VERSION + 1,))
    connection.close()
    assert record(sqlite_context_with_document) == refused(
        f"this database was written with schema version {SCHEMA_VERSION + 1}; "
        f"this service uses version {SCHEMA_VERSION}; rebuild the image with docker compose build")
