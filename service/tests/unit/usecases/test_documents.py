import json
import logging
import shutil
import sqlite3
from contextlib import closing, contextmanager
from dataclasses import replace
from pathlib import Path

import pytest

from database_states import free_pages, leave_free_pages
from fakes import InMemoryWorkspaceFiles, edit_recent_filings
from research_data.domain.errors import MalformedPayload
from research_data.usecases.ports import SecUnavailable
from research_data.fetch.workspace_files import DiskWorkspaceFiles
from research_data.store.sqlite_store import SCHEMA_VERSION, SqliteStore
from research_data.usecases.ports import DatabaseBusy
from research_data.usecases.documents import collect_documents

DOCUMENTS = "tickers/MINI/.raw/documents/MINI"
PRIOR_ANNUAL_REPORT = "0000000000-25-000001"
RESULTS_ACCESSION = "0000000000-26-000011"
FORM4_ACCESSION = "0000000000-26-000013"
EXTRA_ACCESSION = "0000000000-26-000015"
UNSAFE_NAMES = ("../other/mini-ex991.htm", "https://example.com/mini-ex991.htm")
SECTIONS = ("business", "risk_factors", "management_discussion", "market_risk", "notes")
EXECUTIVE_CHANGE_ACCESSION = "0000000000-25-000010"


def read(context, path):
    return context.files.read(path).decode("utf-8")


def test_only_results_announcements_are_collected(context_with_filings):
    receipt = collect_documents(context_with_filings, subject="MINI", ticker="MINI")
    names = [w["path"] for w in receipt.written]
    assert any(n.endswith("press-release-2025-12-31.md") for n in names)
    assert not any("press-release-2025-08-15" in n for n in names)


def test_a_missing_proxy_statement_is_reported_not_fatal(context_without_proxy):
    receipt = collect_documents(context_without_proxy, subject="MINI", ticker="MINI")
    assert receipt.status == "complete_with_gaps" and receipt.missing == ["proxy statement"]


def test_every_document_is_written_and_listed(context_with_filings):
    receipt = collect_documents(context_with_filings, subject="MINI", ticker="MINI")
    assert receipt.status == "complete" and receipt.missing == [] and receipt.reason is None
    assert receipt.written == [
        *({"kind": f"annual_report_{s}", "path": f"{DOCUMENTS}/annual-report-2025/{s}.md", "period": "2025-12-31"}
          for s in SECTIONS),
        *({"kind": f"annual_report_{s}", "path": f"{DOCUMENTS}/annual-report-2024/{s}.md", "period": "2024-12-31"}
          for s in SECTIONS),
        {"kind": "risk_factor_changes", "path": f"{DOCUMENTS}/risk-factor-changes.json", "period": "2025-12-31"},
        {"kind": "press_release", "path": f"{DOCUMENTS}/press-release-2025-12-31.md", "period": "2025-12-31"},
        {"kind": "executive_change", "path": f"{DOCUMENTS}/executive-change-2025-08-15.md", "period": "2025-08-15"},
        {"kind": "proxy_statement", "path": f"{DOCUMENTS}/proxy-statement-2026-03-20.md", "period": None},
    ]


def test_an_annual_report_folder_carries_the_companys_fiscal_year_name(context_with_filings, mini_sec):
    report_ends = {"0000000000-26-000001": "2026-01-31", PRIOR_ANNUAL_REPORT: "2025-02-01"}
    submissions = json.loads((mini_sec / "submissions.json").read_text())
    recent = submissions["filings"]["recent"]
    recent["reportDate"] = [report_ends.get(accession, end)
                            for accession, end in zip(recent["accessionNumber"], recent["reportDate"])]
    (mini_sec / "submissions.json").write_text(json.dumps(submissions))
    revenue = {"start": "2025-02-02", "end": "2026-01-31", "val": 1000, "accn": "0000000000-26-000001",
               "fy": 2025, "fp": "FY", "form": "10-K", "filed": "2026-03-20"}
    company_facts = {"facts": {"us-gaap": {"Revenues": {"units": {"USD": [revenue]}}}}}
    (mini_sec / "company_facts.json").write_text(json.dumps(company_facts))

    receipt = collect_documents(context_with_filings, subject="MINI", ticker="MINI")

    annual_reports = {(w["path"].split("/")[-2], w["period"]) for w in receipt.written
                      if w["kind"].startswith("annual_report_")}
    assert annual_reports == {("annual-report-2025", "2026-01-31"), ("annual-report-2024", "2025-02-01")}


@pytest.mark.parametrize("error", [SecUnavailable(0, "https://data.sec.gov/facts"), MalformedPayload("not facts")])
def test_documents_are_collected_when_company_facts_cannot_be_fetched(context_with_filings, monkeypatch, error):
    def fail(cik):
        raise error

    monkeypatch.setattr(context_with_filings.sec, "company_facts", fail)
    receipt = collect_documents(context_with_filings, subject="MINI", ticker="MINI")
    assert (receipt.status, receipt.missing) == (
        "complete_with_gaps", ["fiscal-year names: company facts unavailable, folders use the calendar year"])
    annual_reports = {(w["path"].split("/")[-2], w["period"]) for w in receipt.written
                      if w["kind"].startswith("annual_report_")}
    assert annual_reports == {("annual-report-2025", "2025-12-31"), ("annual-report-2024", "2024-12-31")}


def test_sections_are_written_as_text_ending_in_one_newline(context_with_filings):
    collect_documents(context_with_filings, subject="MINI", ticker="MINI")
    assert read(context_with_filings, f"{DOCUMENTS}/annual-report-2025/business.md") == (
        "Mini Corp makes small widgets for hobbyists.\n\nIt sells them online and through partner stores.\n")
    management_discussion = read(context_with_filings, f"{DOCUMENTS}/annual-report-2025/management_discussion.md")
    assert management_discussion == "Revenues rose to $1,000 million.\n"


def test_the_notes_of_each_annual_report_are_saved(sqlite_context_with_filings):
    collect_documents(sqlite_context_with_filings, subject="MINI", ticker="MINI")
    notes = read(sqlite_context_with_filings, f"{DOCUMENTS}/annual-report-2025/notes.md")
    assert notes.startswith("Note 1 - Mini Corp recognizes revenue when widgets ship.") and notes.endswith(".\n")
    assert read(sqlite_context_with_filings, f"{DOCUMENTS}/annual-report-2024/notes.md").startswith("Note 1 - ")
    kinds = {row["kind"] for row in sqlite_context_with_filings.store("MINI").rows("documents", "MINI")}
    assert "annual_report_notes" in kinds


def test_a_report_without_notes_is_named_as_missing(context_with_filings, mini_sec):
    report = mini_sec / "0000000000-26-000001" / "mini-20251231.htm"
    report.write_text(report.read_text().replace("Notes to Consolidated Financial Statements", "Notes"))
    receipt = collect_documents(context_with_filings, subject="MINI", ticker="MINI")
    assert receipt.missing == ["notes of the 2025 annual report"]
    assert f"{DOCUMENTS}/annual-report-2025/notes.md" not in [w["path"] for w in receipt.written]


def test_executive_changes_of_the_last_two_years_are_saved(sqlite_context_with_filings, mini_sec):
    old = mini_sec / "0000000000-23-000001"
    old.mkdir()
    (old / "mini-20230110.htm").write_text("<html><body><p>Item 5.02 An old departure.</p></body></html>")
    edit_recent_filings(mini_sec, add=({
        "accessionNumber": "0000000000-23-000001", "filingDate": "2023-01-10", "reportDate": "2023-01-09",
        "form": "8-K", "primaryDocument": "mini-20230110.htm", "items": "5.02",
    },))
    receipt = collect_documents(sqlite_context_with_filings, subject="MINI", ticker="MINI")
    changes = [w["path"] for w in receipt.written if w["kind"] == "executive_change"]
    assert changes == [f"{DOCUMENTS}/executive-change-2025-08-15.md"]
    assert read(sqlite_context_with_filings, changes[0]) == (
        "FORM 8-K\n\nItem 5.02 Departure of Directors or Certain Officers. Jane Roe resigned as Chief Financial "
        "Officer.\n")
    rows = sqlite_context_with_filings.store("MINI").rows("documents", "MINI")
    assert {row["accession"] for row in rows if row["kind"] == "executive_change"} == {EXECUTIVE_CHANGE_ACCESSION}


def test_two_executive_changes_on_one_day_get_different_names(context_with_filings, mini_sec):
    folder = mini_sec / EXTRA_ACCESSION
    shutil.copytree(mini_sec / EXECUTIVE_CHANGE_ACCESSION, folder)
    edit_recent_filings(mini_sec, add=({
        "accessionNumber": EXTRA_ACCESSION, "filingDate": "2025-08-15", "reportDate": "2025-08-15",
        "form": "8-K", "primaryDocument": "mini-20250815.htm", "items": "5.02,9.01",
    },))
    receipt = collect_documents(context_with_filings, subject="MINI", ticker="MINI")
    changes = [w["path"] for w in receipt.written if w["kind"] == "executive_change"]
    assert sorted(changes) == [f"{DOCUMENTS}/executive-change-2025-08-15-{EXTRA_ACCESSION}.md",
                               f"{DOCUMENTS}/executive-change-2025-08-15.md"]


def test_a_current_report_without_item_5_02_is_not_saved_as_an_executive_change(context_with_filings, mini_sec):
    edit_recent_filings(mini_sec, drop=(EXECUTIVE_CHANGE_ACCESSION,), add=({
        "accessionNumber": EXTRA_ACCESSION, "filingDate": "2025-09-01", "reportDate": "2025-09-01",
        "form": "8-K", "primaryDocument": "mini-20250901.htm", "items": "7.01,8.01",
    },))
    receipt = collect_documents(context_with_filings, subject="MINI", ticker="MINI")
    assert receipt.status == "complete"
    assert not any(w["kind"] == "executive_change" for w in receipt.written)


@pytest.mark.parametrize("failure", ["missing", "unsafe name"])
def test_an_unreadable_executive_change_is_named_as_missing_and_does_not_stop_the_collection(
    context_with_filings, mini_sec, failure
):
    if failure == "missing":
        (mini_sec / EXECUTIVE_CHANGE_ACCESSION / "mini-20250815.htm").unlink()
    else:
        edit_recent_filings(mini_sec, drop=(EXECUTIVE_CHANGE_ACCESSION,), add=({
            "accessionNumber": EXECUTIVE_CHANGE_ACCESSION, "filingDate": "2025-08-15", "reportDate": "2025-08-15",
            "form": "8-K", "primaryDocument": "../other/mini.htm", "items": "5.02",
        },))
    receipt = collect_documents(context_with_filings, subject="MINI", ticker="MINI")
    assert (receipt.status, receipt.missing) == ("complete_with_gaps", ["executive change for 2025-08-15"])
    assert any(w["kind"] == "proxy_statement" for w in receipt.written)


def test_the_press_release_is_the_results_exhibit(context_with_filings):
    collect_documents(context_with_filings, subject="MINI", ticker="MINI")
    text = read(context_with_filings, f"{DOCUMENTS}/press-release-2025-12-31.md")
    assert text.startswith("MINI CORP REPORTS FOURTH QUARTER") and "Revenues | $ 260 | $ 236\n" in text


def test_the_proxy_statement_holds_only_its_document_text(context_with_filings):
    collect_documents(context_with_filings, subject="MINI", ticker="MINI")
    text = read(context_with_filings, f"{DOCUMENTS}/proxy-statement-2026-03-20.md")
    assert text.startswith("MINI CORP NOTICE OF 2026 ANNUAL MEETING")


def test_risk_factor_changes_compare_the_two_annual_reports(context_with_filings):
    collect_documents(context_with_filings, subject="MINI", ticker="MINI")
    changes = json.loads(read(context_with_filings, f"{DOCUMENTS}/risk-factor-changes.json"))
    assert changes["added"] == ["New tariffs on imported parts could raise our costs."]
    assert changes["removed"] == ["Our only factory sits on a flood plain."]
    assert changes["changed"] == []


def test_documents_and_insider_transactions_are_stored(sqlite_context_with_filings):
    receipt = collect_documents(sqlite_context_with_filings, subject="MINI", ticker="MINI")
    store = sqlite_context_with_filings.store("MINI")
    documents = store.rows("documents", "MINI")
    assert sorted(row["path"] for row in documents) == sorted(w["path"] for w in receipt.written)
    assert {row["accession"] for row in documents if row["kind"] == "press_release"} == {RESULTS_ACCESSION}
    trades = store.rows("insider_transactions", "MINI")
    assert sorted(row["code"] for row in trades) == ["A", "F", "P", "S"]
    assert {row["insider"] for row in trades} == {"Doe Jane"}
    assert {(row["accession"], row["form"]) for row in trades} == {("0000000000-26-000013", "4")}


def test_the_ownership_form_is_read_from_its_source_xml(context_with_filings, monkeypatch):
    requested = []
    fetch = context_with_filings.sec.filing_file

    def recording(cik, accession, name):
        requested.append(name)
        return fetch(cik, accession, name)

    monkeypatch.setattr(context_with_filings.sec, "filing_file", recording)
    collect_documents(context_with_filings, subject="MINI", ticker="MINI")
    assert "wk-form4_1.xml" in requested and not any(name.startswith("xsl") for name in requested)


def test_an_unreadable_ownership_form_is_counted_not_fatal(sqlite_context_with_broken_form4):
    receipt = collect_documents(sqlite_context_with_broken_form4, subject="MINI", ticker="MINI")
    assert receipt.status == "complete_with_gaps"
    assert receipt.missing == ["1 insider filings could not be read"]
    assert len(sqlite_context_with_broken_form4.store("MINI").rows("insider_transactions", "MINI")) == 4


def test_an_empty_annual_report_section_is_listed_as_missing(sqlite_context_with_filings, mini_sec):
    report = mini_sec / "0000000000-26-000001" / "mini-20251231.htm"
    report.write_text(report.read_text().replace(
        "<div><span>A ten percent move in exchange rates would change revenues by $5 million.</span></div>", ""))
    receipt = collect_documents(sqlite_context_with_filings, subject="MINI", ticker="MINI")
    assert receipt.missing == ["market_risk of the 2025 annual report"]
    assert f"{DOCUMENTS}/annual-report-2025/market_risk.md" not in [w["path"] for w in receipt.written]
    assert not (sqlite_context_with_filings.workspace / DOCUMENTS / "annual-report-2025" / "market_risk.md").exists()


def test_a_single_annual_report_skips_the_comparison(context_with_filings, mini_sec):
    edit_recent_filings(mini_sec, drop=(PRIOR_ANNUAL_REPORT,))
    receipt = collect_documents(context_with_filings, subject="MINI", ticker="MINI")
    assert receipt.missing == ["risk-factor changes"]
    assert not any("risk-factor-changes" in w["path"] or "2024" in w["path"] for w in receipt.written)


def test_a_results_filing_without_an_exhibit_is_listed_as_missing(context_with_filings, mini_sec):
    index = mini_sec / RESULTS_ACCESSION / f"{RESULTS_ACCESSION}-index.html"
    index.write_text(index.read_text().replace("EX-99.1", "EX-99.2"))
    receipt = collect_documents(context_with_filings, subject="MINI", ticker="MINI")
    assert receipt.missing == ["press release for 2025-12-31"]


def test_the_receipt_holds_no_document_text(context_with_filings):
    receipt = collect_documents(context_with_filings, subject="MINI", ticker="MINI")
    serialised = json.dumps(receipt.to_dict())
    for passage in ("widgets", "Revenues rose", "Executive compensation", "flood plain", "260"):
        assert passage not in serialised


def test_an_unknown_ticker_fails_and_creates_nothing(sqlite_context_with_filings):
    receipt = collect_documents(sqlite_context_with_filings, subject="MINI", ticker="NOPE")
    assert receipt.status == "failed" and receipt.reason == "NOPE is not a ticker the SEC lists"
    assert receipt.written == [] and not sqlite_context_with_filings.workspace.exists()


def test_a_failed_sec_call_fails_without_store_rows(sqlite_context_with_filings):
    sqlite_context_with_filings.sec.fail_on = {"mini-ex991.htm"}
    receipt = collect_documents(sqlite_context_with_filings, subject="MINI", ticker="MINI")
    assert receipt.status == "failed" and "503" in receipt.reason and receipt.written == []
    assert not sqlite_context_with_filings.database_path("MINI").exists()


def test_an_unexpected_error_is_logged_and_reported(context_with_filings, monkeypatch, caplog):
    def broken(cik):
        raise RuntimeError("boom")

    monkeypatch.setattr(context_with_filings.sec, "submissions", broken)
    with caplog.at_level(logging.ERROR):
        receipt = collect_documents(context_with_filings, subject="MINI", ticker="MINI")
    assert receipt.status == "failed" and receipt.reason == "internal error: RuntimeError: boom"
    assert "collecting documents for MINI failed" in caplog.text


def test_a_peer_is_stored_in_the_subjects_file_and_folder(sqlite_context_with_filings):
    receipt = collect_documents(sqlite_context_with_filings, subject="NKE", ticker="MINI")
    assert receipt.written[0]["path"] == "tickers/NKE/.raw/documents/MINI/annual-report-2025/business.md"
    assert sqlite_context_with_filings.store("NKE").rows("documents", "MINI")


def _add_form4(mini_sec, edit_xml, primary_document="xslF345X05/wk-form4_1.xml"):
    folder = mini_sec / EXTRA_ACCESSION
    shutil.copytree(mini_sec / FORM4_ACCESSION, folder)
    source = folder / "wk-form4_1.xml"
    source.write_text(edit_xml(source.read_text()))
    edit_recent_filings(mini_sec, add=({
        "accessionNumber": EXTRA_ACCESSION, "filingDate": "2026-03-04", "reportDate": "2026-03-03",
        "form": "4", "primaryDocument": primary_document, "items": "",
    },))


def test_a_form4_about_another_issuer_contributes_nothing(sqlite_context_with_filings, mini_sec):
    _add_form4(mini_sec, lambda xml: xml.replace("<issuerCik>0000000002</issuerCik>", "<issuerCik>777</issuerCik>"))
    receipt = collect_documents(sqlite_context_with_filings, subject="MINI", ticker="MINI")
    assert receipt.status == "complete" and receipt.missing == []
    assert len(sqlite_context_with_filings.store("MINI").rows("insider_transactions", "MINI")) == 4


def test_a_form4_without_an_issuer_identifier_is_unreadable(sqlite_context_with_filings, mini_sec):
    _add_form4(mini_sec, lambda xml: xml.replace("<issuerCik>0000000002</issuerCik>", ""))
    receipt = collect_documents(sqlite_context_with_filings, subject="MINI", ticker="MINI")
    assert receipt.missing == ["1 insider filings could not be read"]
    assert len(sqlite_context_with_filings.store("MINI").rows("insider_transactions", "MINI")) == 4


@pytest.mark.parametrize("primary_document", ["xslF345X05/nested/wk-form4_1.xml", "xslF345X05/https://example.com/x.xml"])
def test_a_form4_source_name_that_is_not_a_plain_file_name_is_unreadable(
    context_with_filings, mini_sec, primary_document
):
    _add_form4(mini_sec, lambda xml: xml, primary_document)
    receipt = collect_documents(context_with_filings, subject="MINI", ticker="MINI")
    assert receipt.missing == ["1 insider filings could not be read"]


@pytest.mark.parametrize("name", UNSAFE_NAMES)
def test_an_exhibit_name_that_is_not_a_plain_file_name_is_not_fetched(context_with_filings, mini_sec, name):
    index = mini_sec / RESULTS_ACCESSION / f"{RESULTS_ACCESSION}-index.html"
    index.write_text(index.read_text().replace(">mini-ex991.htm<", f">{name}<"))
    receipt = collect_documents(context_with_filings, subject="MINI", ticker="MINI")
    assert receipt.missing == ["press release for 2025-12-31"]


def test_two_results_filings_of_one_date_are_both_kept(context_with_filings, mini_sec):
    folder = mini_sec / EXTRA_ACCESSION
    shutil.copytree(mini_sec / RESULTS_ACCESSION, folder)
    (folder / f"{RESULTS_ACCESSION}-index.html").rename(folder / f"{EXTRA_ACCESSION}-index.html")
    edit_recent_filings(mini_sec, add=({
        "accessionNumber": EXTRA_ACCESSION, "filingDate": "2026-02-10", "reportDate": "2025-12-31",
        "form": "8-K", "primaryDocument": "mini-20260205.htm", "items": "2.02,9.01",
    },))
    receipt = collect_documents(context_with_filings, subject="MINI", ticker="MINI")
    releases = [w["path"] for w in receipt.written if w["kind"] == "press_release"]
    assert sorted(releases) == [f"{DOCUMENTS}/press-release-2025-12-31-{EXTRA_ACCESSION}.md",
                                f"{DOCUMENTS}/press-release-2025-12-31.md"]


def test_a_schema_mismatch_leaves_no_document_files(sqlite_context_with_filings):
    path = sqlite_context_with_filings.database_path("MINI")
    SqliteStore(path).close()
    with closing(sqlite3.connect(path)) as connection, connection:
        connection.execute("UPDATE schema_version SET version = ?", (SCHEMA_VERSION + 1,))
    receipt = collect_documents(sqlite_context_with_filings, subject="MINI", ticker="MINI")
    assert receipt.status == "failed" and receipt.reason.startswith("this database was written with schema version")
    assert not (sqlite_context_with_filings.workspace / sqlite_context_with_filings.documents_dir("MINI", "MINI")).exists()


def test_the_file_is_compact_after_the_write(sqlite_context_with_filings):
    path = sqlite_context_with_filings.database_path("MINI")
    SqliteStore(path).close()
    leave_free_pages(path)
    assert collect_documents(sqlite_context_with_filings, subject="MINI", ticker="MINI").status == "complete"
    assert free_pages(path) == 0


def test_a_document_that_cannot_be_written_is_a_failed_receipt(sqlite_context_with_filings, monkeypatch):
    def disk_full(files, path, text):
        raise OSError(28, "No space left on device")

    monkeypatch.setattr(DiskWorkspaceFiles, "save", disk_full)
    receipt = collect_documents(sqlite_context_with_filings, subject="MINI", ticker="MINI")
    assert (receipt.status, receipt.reason, receipt.written) == ("failed", "[Errno 28] No space left on device", [])


def document_rows(context):
    with closing(context.read_store("MINI")) as store:
        return store.rows("documents")


def test_a_save_that_fails_on_the_second_document_leaves_no_row_and_no_partial_file(sqlite_context_with_filings):
    files = InMemoryWorkspaceFiles(fail_on_save=2)
    context = replace(sqlite_context_with_filings, files=files)

    receipt = collect_documents(context, subject="MINI", ticker="MINI")

    assert (receipt.status, receipt.reason, receipt.written) == ("failed", "[Errno 28] No space left on device", [])
    assert document_rows(context) == []
    assert list(files.files) == [f"{DOCUMENTS}/annual-report-2025/business.md"]


def test_a_commit_that_fails_after_the_saves_leaves_complete_files_and_the_rows_as_they_were(
        sqlite_context_with_filings, monkeypatch):
    files = InMemoryWorkspaceFiles()
    context = replace(sqlite_context_with_filings, files=files)
    transaction = SqliteStore.transaction

    @contextmanager
    def refuse_the_commit(store):
        outermost = store._depth == 0
        with transaction(store):
            yield
            if outermost and files.saves:
                raise DatabaseBusy()

    monkeypatch.setattr(SqliteStore, "transaction", refuse_the_commit)
    receipt = collect_documents(context, subject="MINI", ticker="MINI")
    monkeypatch.undo()

    assert (receipt.status, receipt.reason) == ("failed", str(DatabaseBusy()))
    assert document_rows(context) == []
    assert len(files.files) == 14 and all(files.files.values())


def test_a_whole_collection_needs_no_folder_on_disk_for_documents(sqlite_context_with_filings):
    files = InMemoryWorkspaceFiles()
    context = replace(sqlite_context_with_filings, files=files)

    receipt = collect_documents(context, subject="MINI", ticker="MINI")

    assert receipt.status == "complete"
    assert sorted(files.files) == sorted(written["path"] for written in receipt.written)
    assert not (context.workspace / "tickers" / "MINI" / ".raw").exists()
