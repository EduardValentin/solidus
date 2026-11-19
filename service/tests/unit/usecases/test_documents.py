import json
import logging

from fakes import edit_recent_filings
from research_data.usecases.documents import collect_documents

DOCUMENTS = "tickers/MINI/.raw/documents/MINI"
PRIOR_ANNUAL_REPORT = "0000000000-25-000001"
RESULTS_ACCESSION = "0000000000-26-000011"
SECTIONS = ("business", "risk_factors", "management_discussion", "market_risk")


def read(context, path):
    return (context.workspace / path).read_text(encoding="utf-8")


def test_only_results_announcements_are_collected(context_with_filings):
    receipt = collect_documents(context_with_filings, subject="MINI", ticker="MINI")
    names = [w["path"] for w in receipt.written]
    assert any(n.endswith("press-release-2025-12-31.md") for n in names)
    assert not any("2025-08-15" in n for n in names)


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
        {"kind": "proxy_statement", "path": f"{DOCUMENTS}/proxy-statement-2026-03-20.md", "period": None},
    ]


def test_sections_are_written_as_text_ending_in_one_newline(context_with_filings):
    collect_documents(context_with_filings, subject="MINI", ticker="MINI")
    assert read(context_with_filings, f"{DOCUMENTS}/annual-report-2025/business.md") == (
        "Mini Corp makes small widgets for hobbyists.\n\nIt sells them online and through partner stores.\n")
    management_discussion = read(context_with_filings, f"{DOCUMENTS}/annual-report-2025/management_discussion.md")
    assert management_discussion == "Revenues rose to $1,000 million.\n"


def test_the_press_release_is_the_results_exhibit(context_with_filings):
    collect_documents(context_with_filings, subject="MINI", ticker="MINI")
    text = read(context_with_filings, f"{DOCUMENTS}/press-release-2025-12-31.md")
    assert text.startswith("MINI CORP REPORTS FOURTH QUARTER") and "Revenues | $ 260 | $ 236\n" in text


def test_risk_factor_changes_compare_the_two_annual_reports(context_with_filings):
    collect_documents(context_with_filings, subject="MINI", ticker="MINI")
    changes = json.loads(read(context_with_filings, f"{DOCUMENTS}/risk-factor-changes.json"))
    assert changes["added"] == ["New tariffs on imported parts could raise our costs."]
    assert changes["removed"] == ["Our only factory sits on a flood plain."]
    assert changes["changed"] == []


def test_documents_and_insider_transactions_are_stored(context_with_filings):
    receipt = collect_documents(context_with_filings, subject="MINI", ticker="MINI")
    store = context_with_filings.store("MINI")
    documents = store.rows("documents", "MINI")
    assert sorted(row["path"] for row in documents) == sorted(w["path"] for w in receipt.written)
    assert {row["accession"] for row in documents if row["kind"] == "press_release"} == {RESULTS_ACCESSION}
    trades = store.rows("insider_transactions", "MINI")
    assert sorted(row["code"] for row in trades) == ["A", "F", "P", "S"]
    assert {row["insider"] for row in trades} == {"Doe Jane"}


def test_the_ownership_form_is_read_from_its_source_xml(context_with_filings, monkeypatch):
    requested = []
    fetch = context_with_filings.sec.filing_file

    def recording(cik, accession, name):
        requested.append(name)
        return fetch(cik, accession, name)

    monkeypatch.setattr(context_with_filings.sec, "filing_file", recording)
    collect_documents(context_with_filings, subject="MINI", ticker="MINI")
    assert "wk-form4_1.xml" in requested and not any(name.startswith("xsl") for name in requested)


def test_an_unreadable_ownership_form_is_counted_not_fatal(context_with_broken_form4):
    receipt = collect_documents(context_with_broken_form4, subject="MINI", ticker="MINI")
    assert receipt.status == "complete_with_gaps"
    assert receipt.missing == ["1 insider filings could not be read"]
    assert len(context_with_broken_form4.store("MINI").rows("insider_transactions", "MINI")) == 4


def test_an_empty_annual_report_section_is_listed_as_missing(context_with_filings, mini_sec):
    report = mini_sec / "0000000000-26-000001" / "mini-20251231.htm"
    report.write_text(report.read_text().replace(
        "<div><span>A ten percent move in exchange rates would change revenues by $5 million.</span></div>", ""))
    receipt = collect_documents(context_with_filings, subject="MINI", ticker="MINI")
    assert receipt.missing == ["market_risk of the 2025 annual report"]
    assert f"{DOCUMENTS}/annual-report-2025/market_risk.md" not in [w["path"] for w in receipt.written]
    assert not (context_with_filings.workspace / DOCUMENTS / "annual-report-2025" / "market_risk.md").exists()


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


def test_an_unknown_ticker_fails_and_creates_nothing(context_with_filings):
    receipt = collect_documents(context_with_filings, subject="MINI", ticker="NOPE")
    assert receipt.status == "failed" and receipt.reason == "NOPE is not a ticker the SEC lists"
    assert receipt.written == [] and not context_with_filings.workspace.exists()


def test_a_failed_sec_call_fails_without_store_rows(context_with_filings):
    context_with_filings.sec.fail_on = {"mini-ex991.htm"}
    receipt = collect_documents(context_with_filings, subject="MINI", ticker="MINI")
    assert receipt.status == "failed" and "503" in receipt.reason and receipt.written == []
    assert not context_with_filings.database_path("MINI").exists()


def test_an_unexpected_error_is_logged_and_reported(context_with_filings, monkeypatch, caplog):
    def broken(cik):
        raise RuntimeError("boom")

    monkeypatch.setattr(context_with_filings.sec, "submissions", broken)
    with caplog.at_level(logging.ERROR):
        receipt = collect_documents(context_with_filings, subject="MINI", ticker="MINI")
    assert receipt.status == "failed" and receipt.reason == "internal error: RuntimeError: boom"
    assert "collecting documents for MINI failed" in caplog.text


def test_a_peer_is_stored_in_the_subjects_file_and_folder(context_with_filings):
    receipt = collect_documents(context_with_filings, subject="NKE", ticker="MINI")
    assert receipt.written[0]["path"] == "tickers/NKE/.raw/documents/MINI/annual-report-2025/business.md"
    assert context_with_filings.store("NKE").rows("documents", "MINI")
