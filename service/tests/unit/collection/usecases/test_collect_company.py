import json
import logging
import shutil
from collections import Counter
from contextlib import closing
from dataclasses import replace
from datetime import UTC, datetime

import pytest
from fakes import InMemoryStore
from support.mini_company import add_annual_report_for_2026
from solidus.collection.usecases.corrections import Corrections
from solidus.kernel.records import Breakdown, BreakdownMember, CheckResult, Company, LineItemMapping
from solidus.collection.usecases import collect_company as collecting, derivation
from solidus.collection.usecases.collect_company import _receipt, collect_company
from solidus.collection.usecases.derivation import derive_company, save_breakdown, save_mapping, Sources
from solidus.collection.usecases.report_tables import report_data
from solidus.collection.usecases.mappings import propose_mapping

MINI_ACCESSION = "0000000000-26-000001"
COLLECTED_AT = datetime(2026, 11, 19, 12, 0, tzinfo=UTC)


def status(receipt, item):
    return next(line.status for line in receipt.line_items if line.name == item)


def check(receipt, name, year):
    return next(c for c in receipt.checks if c.name == name and c.fiscal_year == year)


def test_mini_company_collects_with_gaps(context_mini):
    receipt = collect_company(context_mini, ticker="MINI")
    assert receipt.status == "complete_with_gaps"
    assert status(receipt, "revenue") == "resolved" and status(receipt, "operating_income") == "unmapped"
    assert "data" not in receipt.to_dict() and "rows" not in receipt.to_dict()


def test_sec_failure_returns_a_failed_receipt_and_keeps_the_database(context_mini):
    collect_company(context_mini, ticker="MINI")
    before = context_mini.store().rows("income_statement", "MINI")
    context_mini.sec.fail_on = {"mini-20251231_htm.xml"}
    receipt = collect_company(context_mini, ticker="MINI")
    assert receipt.status == "failed" and "503" in receipt.reason
    assert context_mini.store().rows("income_statement", "MINI") == before


def test_unknown_ticker_fails_with_a_reason(context_mini):
    assert collect_company(context_mini, ticker="NOPE").reason == "NOPE is not a ticker the SEC lists"


def test_stored_agent_mapping_is_reapplied_on_the_next_collection(context_mini):
    collect_company(context_mini, ticker="MINI")
    save_mapping(context_mini.store(), "MINI", LineItemMapping(
        "operating_income", "us-gaap:GrossProfit - us-gaap:SellingGeneralAndAdministrativeExpense", None, None, "agent"))
    receipt = collect_company(context_mini, ticker="MINI")
    assert status(receipt, "operating_income") == "computed"
    assert [m.origin for m in context_mini.store().mappings("MINI")] == ["agent"]



def test_the_company_is_stored_with_its_collection_time(context_mini):
    collect_company(context_mini, ticker="MINI")
    [company] = context_mini.store().rows("companies")
    assert company["collected_at"] == context_mini.now().isoformat()


def test_receipt_describes_the_company_periods_and_sources(context_mini):
    receipt = collect_company(context_mini, ticker="MINI")
    assert receipt.company == {"ticker": "MINI", "name": "Mini Corp", "sec_identifier": "0000000002",
                               "fiscal_year_end": "1231"}
    assert receipt.periods == {"annual": [2024, 2025], "quarterly": ["FY2024Q4", "FY2025Q4"],
                               "latest_quarters": ["FY2024Q4", "FY2025Q4"], "latest_period_end": "2025-12-31",
                               "year_end_changes": []}
    assert [source["endpoint"] for source in receipt.sources] == [
        "ticker list", "submissions", "company facts", f"filing {MINI_ACCESSION}"]
    assert {source["retrieved_at"] for source in receipt.sources} == {context_mini.now().isoformat()}
    assert receipt.reason is None


def test_fewer_than_eight_quarters_are_all_named(context_mini):
    receipt = collect_company(context_mini, ticker="MINI")
    assert receipt.periods["latest_quarters"] == receipt.periods["quarterly"]


def test_gaps_name_the_years_affected(context_mini):
    receipt = collect_company(context_mini, ticker="MINI")
    [line] = [line for line in receipt.line_items if line.name == "operating_income"]
    assert line.detail == "unmapped in 2024, 2025"
    assert next(line.detail for line in receipt.line_items if line.name == "revenue") == ""


def test_receipt_lists_latest_year_checks_and_earlier_failures(context_mini):
    receipt = collect_company(context_mini, ticker="MINI")
    assert {c.fiscal_year for c in receipt.checks if c.status != "fail"} == {2025}
    assert check(receipt, "balance_sheet_coverage", 2024).status == "fail"


def test_checks_summary_counts_every_stored_check_by_status(context_mini):
    receipt = collect_company(context_mini, ticker="MINI")
    stored = context_mini.store().rows("checks", "MINI")
    assert receipt.checks_summary == dict(Counter(row["status"] for row in stored))
    assert sum(receipt.checks_summary.values()) == len(stored) > len(receipt.checks)


def test_receipt_dict_is_json_and_holds_no_figures(context_mini):
    receipt = collect_company(context_mini, ticker="MINI")
    data = json.loads(json.dumps(receipt.to_dict()))
    assert set(data) == {"status", "company", "periods", "line_items", "checks", "checks_summary",
                         "sources", "reason", "skipped_filings", "chosen_breakdowns"}
    assert all(set(line) == {"name", "status", "detail"} for line in data["line_items"])
    assert all(set(c) == {"name", "fiscal_year", "status", "detail"} for c in data["checks"])


def test_filed_rows_and_segment_figures_reach_the_store(context_mini):
    collect_company(context_mini, ticker="MINI")
    store = context_mini.store()
    filed = store.rows("filed_statement", "MINI", accession=MINI_ACCESSION)
    assert {row["statement"] for row in filed} == {"income", "balance"}
    assert sorted(row["member_labels"] for row in store.rows("segments", "MINI")) == ["North", "South"]
    assert [row["accession"] for row in store.rows("filings", "MINI")] == [MINI_ACCESSION]


def test_quarterly_reports_after_the_latest_annual_report_are_stored(context_mini, mini_sec):
    quarterly_accession = "0000000000-26-000002"
    shutil.copytree(mini_sec / MINI_ACCESSION, mini_sec / quarterly_accession)
    submissions_path = mini_sec / "submissions.json"
    submissions = json.loads(submissions_path.read_text())
    recent = submissions["filings"]["recent"]
    for column, value in (("accessionNumber", quarterly_accession), ("filingDate", "2026-05-08"),
                          ("reportDate", "2026-03-31"), ("form", "10-Q"),
                          ("primaryDocument", "mini-20260331.htm"), ("items", "")):
        recent[column].append(value)
    submissions_path.write_text(json.dumps(submissions))
    receipt = collect_company(context_mini, ticker="MINI")
    store = context_mini.store()
    assert receipt.sources[-1]["endpoint"] == f"filing {quarterly_accession}"
    assert {row["fiscal_year"] for row in store.rows("filed_statement", "MINI", accession=quarterly_accession)} == {2026}
    assert [row["form"] for row in store.rows("filings", "MINI")] == ["10-K", "10-Q"]


def test_only_facts_behind_found_values_are_stored(context_mini):
    collect_company(context_mini, ticker="MINI")
    concepts = {row["concept"] for row in context_mini.store().rows("facts", "MINI")}
    assert "us-gaap:Revenues" in concepts and "mini:TreasuryBillsCurrent" not in concepts


def test_a_filing_without_structured_data_is_skipped(context_mini, mini_sec):
    index_path = mini_sec / MINI_ACCESSION / "index.json"
    index = json.loads(index_path.read_text())
    index["directory"]["item"] = [i for i in index["directory"]["item"] if i["name"] != "mini-20251231_htm.xml"]
    index_path.write_text(json.dumps(index))
    receipt = collect_company(context_mini, ticker="MINI")
    assert receipt.status == "complete_with_gaps"
    assert check(receipt, "balance_sheet_coverage", 2025).status == "not_checked"
    assert receipt.skipped_filings == [MINI_ACCESSION]
    assert context_mini.store().rows("filed_statement", "MINI") == []
    assert [row["accession"] for row in context_mini.store().rows("filings", "MINI")] == [MINI_ACCESSION]


PLAIN_SCHEMA = b"""<?xml version="1.0"?>
<xsd:schema xmlns:xsd="http://www.w3.org/2001/XMLSchema" xmlns:link="http://www.xbrl.org/2003/linkbase"
    xmlns:xlink="http://www.w3.org/1999/xlink" targetNamespace="http://mini/2025">
  <xsd:annotation><xsd:appinfo>
    <link:linkbaseRef xlink:type="simple" xlink:href="mini-20251231_def.xml"/>
  </xsd:appinfo></xsd:annotation>
</xsd:schema>"""


def with_structure_files(mini_sec, *names):
    folder = mini_sec / MINI_ACCESSION
    (folder / "mini-20251231.xsd").write_bytes(PLAIN_SCHEMA)
    kept = {"FilingSummary.xml", "mini-20251231_htm.xml", "mini-20251231.xsd", *names}
    items = [{"name": name} for name in sorted(kept)]
    (folder / "index.json").write_text(json.dumps({"directory": {"item": items}}))


def test_a_filing_whose_schema_embeds_no_linkbases_is_skipped(context_mini, mini_sec):
    with_structure_files(mini_sec)
    receipt = collect_company(context_mini, ticker="MINI")
    assert receipt.status == "complete_with_gaps" and receipt.skipped_filings == [MINI_ACCESSION]
    assert context_mini.store().rows("filed_statement", "MINI") == []


def test_a_filing_without_labels_in_its_files_or_schema_is_skipped(context_mini, mini_sec):
    with_structure_files(mini_sec, "mini-20251231_pre.xml", "mini-20251231_cal.xml")
    receipt = collect_company(context_mini, ticker="MINI")
    assert receipt.status == "complete_with_gaps" and receipt.skipped_filings == [MINI_ACCESSION]
    assert context_mini.store().rows("filed_statement", "MINI") == []


def test_a_malformed_payload_fails_and_writes_nothing(context_mini, mini_sec):
    (mini_sec / "company_facts.json").write_text("{}")
    receipt = collect_company(context_mini, ticker="MINI")
    assert receipt.status == "failed" and receipt.reason == "company facts payload is missing facts"
    assert context_mini.read_store().companies() == []


def test_a_company_without_an_annual_report_fails(context_mini, mini_sec):
    facts_path = mini_sec / "company_facts.json"
    facts_path.write_text(facts_path.read_text().replace('"10-K"', '"10-Q"'))
    receipt = collect_company(context_mini, ticker="MINI")
    assert receipt.status == "failed" and receipt.reason == "MINI files no annual report on form 10-K"


def _set_fact(mini_sec, concept, end, value):
    path = mini_sec / "company_facts.json"
    payload = json.loads(path.read_text())
    taxonomy, name = concept.split(":")
    for entries in payload["facts"][taxonomy][name]["units"].values():
        for entry in entries:
            if entry["end"] == end:
                entry["val"] = value
    path.write_text(json.dumps(payload))


def _set_filed(mini_sec, concept, context, value):
    path = mini_sec / MINI_ACCESSION / "mini-20251231_htm.xml"
    text = path.read_text()
    old = next(line for line in text.splitlines() if f"<{concept} contextRef=\"{context}\"" in line)
    path.write_text(text.replace(old, f'  <{concept} contextRef="{context}" unitRef="usd" decimals="0">{value}</{concept}>'))


def test_a_failed_value_agreement_reaches_the_receipt_without_figures(context_mini, mini_sec):
    collect_company(context_mini, ticker="MINI")
    save_mapping(context_mini.store(), "MINI", LineItemMapping(
        "total_liabilities", "us-gaap:LiabilitiesAndStockholdersEquity - us-gaap:StockholdersEquity", None, None,
        "agent"))
    _set_fact(mini_sec, "us-gaap:Revenues", "2025-12-31", 1001)
    _set_fact(mini_sec, "us-gaap:LiabilitiesAndStockholdersEquity", "2025-12-31", 1002)
    _set_fact(mini_sec, "us-gaap:StockholdersEquity", "2025-12-31", 502)
    receipt = collect_company(context_mini, ticker="MINI")
    assert check(receipt, "value_agreement:revenue", 2025).detail == (
        "us-gaap:Revenues disagrees with the filed statement")
    assert check(receipt, "value_agreement:total_liabilities", 2025).detail == (
        "us-gaap:LiabilitiesAndStockholdersEquity, us-gaap:StockholdersEquity disagree with the filed statement")
    [stored] = context_mini.store().rows("checks", "MINI", name="value_agreement:revenue", fiscal_year=2025)
    assert stored["detail"] == "us-gaap:Revenues: stored 1001, filed 1000.0"


def test_a_failing_check_without_a_summary_puts_no_figure_in_the_receipt(collected_mini):
    derived = derive_company(collected_mini, ticker="MINI")
    failing = CheckResult("future_check", 2025, "fail", "stored 1001 vs 1000.0")
    receipt = _receipt(replace(derived, checks=[failing]), Sources(collected_mini.now))
    assert [(c.name, c.fiscal_year, c.status, c.detail) for c in receipt.checks] == [
        ("future_check", 2025, "fail", "")]
    assert not any(character.isdigit() for c in receipt.checks for character in c.detail)


def test_corrections_given_to_a_derivation_are_applied(collected_mini):
    bills = LineItemMapping("short_term_investments", "mini:TreasuryBillsCurrent", None, None, "agent")
    derived = derive_company(collected_mini, ticker="MINI", extra=Corrections(mappings=[bills]))
    assert {v.status for v in derived.values if v.line_item == "short_term_investments" and v.period_type == "FY"} == {
        "resolved"}


def test_a_failed_identity_reaches_the_receipt_without_figures(context_mini, mini_sec):
    _set_fact(mini_sec, "us-gaap:Assets", "2025-12-31", 1100)
    _set_filed(mini_sec, "us-gaap:Assets", "i-2025", 1100)
    receipt = collect_company(context_mini, ticker="MINI")
    assert check(receipt, "balance_sheet_foots", 2025).detail == "does not add up"
    assert not any(character.isdigit() for c in receipt.checks for character in c.detail)
    [stored] = context_mini.store().rows("checks", "MINI", name="balance_sheet_foots", fiscal_year=2025)
    assert stored["detail"] == "total_assets 1100.0 vs 1000.0"


def test_an_unexpected_error_fails_the_collection_and_writes_nothing(context_mini, monkeypatch, caplog):
    collect_company(context_mini, ticker="MINI")
    before = context_mini.store().rows("income_statement", "MINI")

    def broken(values):
        raise RuntimeError("boom")

    monkeypatch.setattr("solidus.collection.usecases.derivation.compute_metrics", broken)
    with caplog.at_level(logging.ERROR):
        receipt = collect_company(context_mini, ticker="MINI")
    assert receipt.status == "failed" and receipt.reason == "internal error: RuntimeError: boom"
    assert caplog.records[-1].exc_info is not None
    assert context_mini.store().rows("income_statement", "MINI") == before


def test_a_failure_on_a_first_collection_stores_no_company(context_mini, monkeypatch):
    monkeypatch.setattr("solidus.collection.usecases.derivation.compute_metrics", lambda values: 1 / 0)
    assert collect_company(context_mini, ticker="MINI").status == "failed"
    assert context_mini.read_store().companies() == []


def test_the_ticker_is_uppercased(context_mini):
    receipt = collect_company(context_mini, ticker="mini")
    assert receipt.company["ticker"] == "MINI"
    assert [each.company.ticker for each in context_mini.read_store().companies()] == ["MINI"]


def test_a_peer_is_stored_once_and_linked(context_mini):
    collect_company(context_mini, ticker="MINI")
    with closing(context_mini.store()) as store:
        for owner in ("AAA", "BBB"):
            store.upsert_company(Company(owner, "0000000001", f"{owner} Inc", "--12-31"), COLLECTED_AT)
            store.link_peer(owner, "MINI")
        collect_company(context_mini, ticker="MINI")
        assert [each.company.ticker for each in store.companies()] == ["AAA", "BBB", "MINI"]
        assert (store.peers("AAA"), store.peers("BBB"), store.peers("MINI")) == (["MINI"], ["MINI"], [])
        assert [peer.ticker for peer in report_data(store, "AAA").peers] == ["MINI"]
        assert report_data(store, "MINI").peers == []


def test_an_annual_report_on_an_older_submissions_page_is_found(context_mini, mini_sec):
    page_name = "CIK0000000002-submissions-001.json"
    submissions_path = mini_sec / "submissions.json"
    submissions = json.loads(submissions_path.read_text())
    (mini_sec / page_name).write_text(json.dumps(submissions["filings"]["recent"]))
    submissions["filings"] = {
        "recent": {"accessionNumber": ["0000000000-26-000009"], "filingDate": ["2026-10-01"],
                   "reportDate": [""], "form": ["8-K"], "primaryDocument": ["a8k.htm"], "items": ["2.02"]},
        "files": [{"name": page_name, "filingFrom": "2026-02-15", "filingTo": "2026-02-15"},
                  {"name": "CIK0000000002-submissions-000.json", "filingFrom": "2001-01-01",
                   "filingTo": "2010-12-31"}],
    }
    submissions_path.write_text(json.dumps(submissions))
    receipt = collect_company(context_mini, ticker="MINI")
    assert f"submissions page {page_name}" in [source["endpoint"] for source in receipt.sources]
    assert [row["accession"] for row in context_mini.store().rows("filings", "MINI")] == [MINI_ACCESSION]


def _add_quarterly_report(mini_sec, accession, filed):
    shutil.copytree(mini_sec / MINI_ACCESSION, mini_sec / accession)
    path = mini_sec / "submissions.json"
    submissions = json.loads(path.read_text())
    recent = submissions["filings"]["recent"]
    for column, value in (("accessionNumber", accession), ("filingDate", filed), ("reportDate", "2026-03-31"),
                          ("form", "10-Q"), ("primaryDocument", "q.htm"), ("items", "")):
        recent[column].append(value)
    path.write_text(json.dumps(submissions))


def test_filed_rows_of_filings_no_longer_collected_are_pruned(context_mini, mini_sec):
    quarterly, annual_2026 = "0000000000-26-000002", "0000000000-27-000001"
    _add_quarterly_report(mini_sec, quarterly, "2026-05-08")
    collect_company(context_mini, ticker="MINI")
    assert context_mini.store().rows("filed_statement", "MINI", accession=quarterly)

    add_annual_report_for_2026(mini_sec, annual_2026)
    receipt = collect_company(context_mini, ticker="MINI")
    store = context_mini.store()
    assert receipt.periods["annual"] == [2024, 2025, 2026]
    assert store.rows("filed_statement", "MINI", accession=quarterly) == []
    assert store.rows("segments", "MINI", accession=quarterly) == []
    assert {row["accession"] for row in store.rows("filed_statement", "MINI")} == {MINI_ACCESSION, annual_2026}


QUARTERLY_REPORTS_2025 = (
    ("0000000000-25-000101", "2025-01-01", "2025-03-31", "2025-04-24", 240.0, 280.0),
    ("0000000000-25-000102", "2025-04-01", "2025-06-30", "2025-07-21", 250.0, 290.0),
    ("0000000000-25-000103", "2025-07-01", "2025-09-30", "2025-10-28", 255.0, 295.0),
)


def _entry(start, end, value, accession, form, filed):
    return {**({"start": start} if start else {}), "end": end, "val": value, "accn": accession, "form": form,
            "filed": filed}


def _add_quarters_with_cover_counts(mini_sec):
    path = mini_sec / "company_facts.json"
    payload = json.loads(path.read_text())
    gaap = payload["facts"]["us-gaap"]
    for accession, start, end, cover_date, revenue, cash in QUARTERLY_REPORTS_2025:
        filed = cover_date
        gaap["Revenues"]["units"]["USD"].append(_entry(start, end, revenue, accession, "10-Q", filed))
        gaap["CashAndCashEquivalentsAtCarryingValue"]["units"]["USD"].append(
            _entry(None, end, cash, accession, "10-Q", filed))
    cover = [_entry(None, cover_date, 1_000_000, accession, "10-Q", cover_date)
             for accession, _, _, cover_date, _, _ in QUARTERLY_REPORTS_2025]
    cover += [_entry(None, "2025-01-20", 1_000_000, "0000000000-25-000001", "10-K", "2025-02-14"),
              _entry(None, "2026-01-20", 1_000_000, MINI_ACCESSION, "10-K", "2026-02-15")]
    payload["facts"]["dei"] = {"EntityCommonStockSharesOutstanding": {"units": {"shares": cover}}}
    path.write_text(json.dumps(payload))


def test_cover_page_share_dates_never_become_quarter_ends(context_mini, mini_sec):
    _add_quarters_with_cover_counts(mini_sec)
    receipt = collect_company(context_mini, ticker="MINI")
    quarters = context_mini.store().rows("quarters", "MINI", period_type="Q")
    assert sorted({row["period_end"] for row in quarters}) == [
        "2024-12-31", "2025-03-31", "2025-06-30", "2025-09-30", "2025-12-31"]
    labels = Counter((row["line_item"], row["fiscal_year"], row["fiscal_quarter"]) for row in quarters)
    assert max(labels.values()) == 1
    assert "shares_outstanding" not in {row["line_item"] for row in quarters}
    [trailing] = context_mini.store().rows("quarters", "MINI", line_item="revenue", period_type="TTM")
    assert trailing["value"] == 1000.0
    assert receipt.periods["latest_period_end"] == "2025-12-31"
    assert status(receipt, "shares_outstanding") == "resolved"


def test_a_not_reported_line_is_not_a_gap_in_the_receipt(collected_mini):
    bills = LineItemMapping("short_term_investments", "mini:TreasuryBillsCurrent", None, None, "agent")
    save_mapping(collected_mini.store(), "MINI", bills)
    receipt = collect_company(collected_mini, ticker="MINI")
    [goodwill] = [line for line in receipt.line_items if line.name == "goodwill"]
    assert (goodwill.status, goodwill.detail) == ("not_reported", "not reported in 2024, 2025")
    quarters = collected_mini.store().rows("quarters", "MINI", line_item="goodwill")
    assert [(row["period_type"], row["status"], row["value"]) for row in quarters] == [
        ("Q", "not_reported", None), ("Q", "not_reported", None), ("TTM", "not_reported", None)]

    derived = derive_company(collected_mini, ticker="MINI")
    without_gaps = replace(
        derived,
        values=[v for v in derived.values if v.status in ("resolved", "computed", "not_reported")],
        checks=[c for c in derived.checks if c.status != "fail"],
    )
    assert any(v.status == "not_reported" for v in without_gaps.values)
    assert _receipt(without_gaps, Sources(collected_mini.now)).status == "complete"



def test_a_fully_assigned_balance_sheet_with_an_own_tag_marks_absent_lines_not_reported(
        collected_mini_without_own_tag_facts):
    context = collected_mini_without_own_tag_facts
    bills = LineItemMapping("short_term_investments", "mini:TreasuryBillsCurrent", None, None, "agent")
    save_mapping(context.store(), "MINI", bills)
    receipt = collect_company(context, ticker="MINI")
    assert check(receipt, "balance_sheet_coverage", 2025).status == "pass"
    [goodwill] = [line for line in receipt.line_items if line.name == "goodwill"]
    assert (goodwill.status, goodwill.detail) == ("not_reported", "not reported in 2024, 2025")
    store = context.store()
    [stored] = store.rows("balance_sheet", "MINI", line_item="short_term_investments", fiscal_year=2025)
    assert (stored["value"], stored["status"]) == (200.0, "resolved")
    quarters = store.rows("quarters", "MINI", line_item="short_term_investments", period_type="Q")
    assert quarters and all(row["value"] is None for row in quarters)
    assert {row["detail"] for row in quarters} == {"no quarterly value for mini:TreasuryBillsCurrent"}


BILLS = "mini:TreasuryBillsCurrent"


def with_bills_as_investments_in_2025_only(context):
    store = context.store()
    save_mapping(store, "MINI", LineItemMapping("short_term_investments", BILLS, 2025, 2025, "agent"))
    save_mapping(store, "MINI", LineItemMapping("other_assets", BILLS, 2024, 2024, "agent"))
    return store


def investment_rows(store, table):
    return [(row["period_type"], row["fiscal_year"], row["fiscal_quarter"], row["value"], row["status"])
            for row in store.rows(table, "MINI", line_item="short_term_investments")]


def test_a_line_found_in_the_latest_year_and_not_reported_the_year_before_keeps_its_quarterly_figures(
        collected_mini):
    store = with_bills_as_investments_in_2025_only(collected_mini)
    receipt = collect_company(collected_mini, ticker="MINI")
    assert (receipt.status, receipt.reason) == ("complete_with_gaps", None)
    assert investment_rows(store, "balance_sheet") == [
        ("FY", 2024, None, None, "not_reported"), ("FY", 2025, None, 200.0, "resolved")]
    assert investment_rows(store, "quarters") == [
        ("Q", 2024, 4, 100.0, "resolved"), ("Q", 2025, 4, 200.0, "resolved"), ("TTM", 2025, 4, 200.0, "resolved")]


def test_a_quarter_without_a_figure_takes_the_not_reported_mark_of_its_year(collected_mini_without_own_tag_facts):
    context = collected_mini_without_own_tag_facts
    store = with_bills_as_investments_in_2025_only(context)
    receipt = collect_company(context, ticker="MINI")
    assert (receipt.status, receipt.reason) == ("complete_with_gaps", None)
    assert investment_rows(store, "quarters") == [
        ("Q", 2024, 4, None, "not_reported"), ("Q", 2025, 4, None, "unmapped"), ("TTM", 2025, 4, None, "unmapped")]


def labels(values):
    return Counter((v.line_item, v.period_type, v.fiscal_year, v.fiscal_quarter) for v in values)


def test_no_two_derived_values_share_a_line_item_and_period(collected_mini, collected_mini_without_own_tag_facts):
    for context in (collected_mini, collected_mini_without_own_tag_facts):
        with_bills_as_investments_in_2025_only(context)
        derived = derive_company(context, ticker="MINI")
        assert any(v.status == "not_reported" and v.period_type == "Q" for v in derived.values)
        assert max(labels(derived.values).values()) == 1


def test_a_collection_stores_a_line_item_without_a_source_as_not_reported_in_each_covered_year(
        collected_mini_without_own_tag_facts):
    context = collected_mini_without_own_tag_facts
    bills = LineItemMapping("short_term_investments", "mini:TreasuryBillsCurrent", None, None, "agent")
    save_mapping(context.store(), "MINI", bills)
    receipt = collect_company(context, ticker="MINI")
    stored_checks = context.store().rows("checks", "MINI", name="balance_sheet_coverage")
    covered = [row["fiscal_year"] for row in stored_checks if row["status"] == "pass"]
    assert covered
    rows = context.store().rows("balance_sheet", "MINI", line_item="other_equity")
    assert sorted((row["fiscal_year"], row["value"], row["status"], row["detail"]) for row in rows) == [
        (year, None, "not_reported",
         f"no line on the fiscal {year} balance sheet: every line with an amount is assigned to another line item")
        for year in sorted(covered)]
    assert status(receipt, "other_equity") == "not_reported"
    assert receipt.status == "complete_with_gaps"


def test_an_unexpected_store_error_is_a_failed_receipt_and_keeps_the_database(collected_mini, monkeypatch, caplog):
    before = collected_mini.store().rows("income_statement", "MINI")

    def refuse(self, ticker, values):
        raise RuntimeError("the store failed")

    monkeypatch.setattr(InMemoryStore, "replace_values", refuse)
    with caplog.at_level(logging.ERROR):
        receipt = collect_company(collected_mini, ticker="MINI")
    assert (receipt.status, receipt.reason) == (
        "failed", "could not store the figures: RuntimeError: the store failed")
    assert caplog.records[-1].exc_info is not None
    assert collected_mini.store().rows("income_statement", "MINI") == before


FIRST_QUARTER_ACCESSION = "0000000000-26-000002"
WITHOUT_DEBT = {
    "Current portion of long-term debt": "Accrued liabilities", "Long-term debt": "Other long-term liabilities",
    "LongTermDebtCurrent": "AccruedLiabilitiesCurrent", "LongTermDebtNoncurrent": "OtherLiabilitiesNoncurrent",
}
ANNUAL_REPORT_DATED_AS_THE_FIRST_QUARTER = {
    "<instant>2025-12-31</instant>": "<instant>2026-03-31</instant>",
    "<instant>2024-12-31</instant>": "<instant>2025-12-31</instant>",
    "<startDate>2025-01-01</startDate><endDate>2025-12-31</endDate>":
        "<startDate>2026-01-01</startDate><endDate>2026-03-31</endDate>",
    "<startDate>2024-01-01</startDate><endDate>2024-12-31</endDate>":
        "<startDate>2025-01-01</startDate><endDate>2025-03-31</endDate>",
}


def _reword(path, replacements):
    for file in ([path] if path.is_file() else sorted(path.iterdir())):
        text = file.read_text()
        for old, new in replacements.items():
            text = text.replace(old, new)
        file.write_text(text)


def _add_first_quarter_of_2026(mini_sec):
    _add_quarterly_report(mini_sec, FIRST_QUARTER_ACCESSION, "2026-05-08")
    _reword(mini_sec / FIRST_QUARTER_ACCESSION / "mini-20251231_htm.xml", ANNUAL_REPORT_DATED_AS_THE_FIRST_QUARTER)
    path = mini_sec / "company_facts.json"
    payload = json.loads(path.read_text())
    reported = (("us-gaap", "Revenues", "2026-01-01", 260.0),
                ("us-gaap", "CashAndCashEquivalentsAtCarryingValue", None, 300.0),
                ("mini", "TreasuryBillsCurrent", None, 200.0))
    for taxonomy, name, start, value in reported:
        payload["facts"][taxonomy][name]["units"]["USD"].append(
            _entry(start, "2026-03-31", value, FIRST_QUARTER_ACCESSION, "10-Q", "2026-05-08"))
    path.write_text(json.dumps(payload))


def test_quarter_refresh_reuses_the_company_mapping_with_the_new_quarters_own_facts(collected_mini, mini_sec):
    assert propose_mapping(collected_mini, ticker="MINI", line_item="short_term_investments",
                           expression=BILLS, fiscal_year_from=2025, fiscal_year_to=2025).accepted
    _add_first_quarter_of_2026(mini_sec)

    receipt = collect_company(collected_mini, ticker="MINI")

    assert receipt.reason is None
    with closing(collected_mini.read_store()) as store:
        [row] = store.rows("quarters", "MINI", line_item="short_term_investments",
                           period_type="Q", fiscal_year=2026, fiscal_quarter=1)
        assert row["value"] == 200 and row["expression"] == BILLS
        assert not store.mapping_examples("OTHER")


def _collect_a_company_without_debt(context, mini_sec):
    _reword(mini_sec / MINI_ACCESSION, WITHOUT_DEBT)
    _reword(mini_sec / "company_facts.json", WITHOUT_DEBT)
    collect_company(context, ticker="MINI")
    store = context.store()
    save_mapping(store, "MINI", LineItemMapping("short_term_investments", BILLS, None, None, "agent"))
    save_mapping(store, "MINI", LineItemMapping(
        "other_liabilities", "us-gaap:OtherLiabilitiesNoncurrent + us-gaap:AccruedLiabilitiesCurrent", None, None,
        "agent"))
    collect_company(context, ticker="MINI")
    return store


def net_debt(store, period_type):
    [row] = store.rows("metrics", "MINI", metric="net_debt", fiscal_year=2026, period_type=period_type)
    return row["value"], row["inputs_not_reported"]


def debt_in_the_first_quarter(store):
    return {(row["period_type"], row["status"], row["detail"]) for row in store.rows(
        "quarters", "MINI", line_item="long_term_debt", fiscal_year=2026, fiscal_quarter=1)}


def test_a_quarter_after_the_annual_report_counts_no_debt_when_its_balance_sheet_is_fully_assigned(
        context_mini, mini_sec):
    _add_first_quarter_of_2026(mini_sec)
    _reword(mini_sec / FIRST_QUARTER_ACCESSION, WITHOUT_DEBT)
    store = _collect_a_company_without_debt(context_mini, mini_sec)
    [annual] = store.rows("balance_sheet", "MINI", line_item="long_term_debt", fiscal_year=2025)
    assert annual["status"] == "not_reported"
    assert {status for _, status, _ in debt_in_the_first_quarter(store)} == {"not_reported"}
    assert net_debt(store, "Q") == net_debt(store, "TTM") == (-500.0, "long_term_debt,current_debt")


def test_debt_first_shown_on_a_quarterly_balance_sheet_leaves_quarterly_net_debt_empty(context_mini, mini_sec):
    _add_first_quarter_of_2026(mini_sec)
    _reword(mini_sec / FIRST_QUARTER_ACCESSION, WITHOUT_DEBT | {"LongTermDebtNoncurrent": "SeniorNotes"})
    store = _collect_a_company_without_debt(context_mini, mini_sec)
    [annual] = store.rows("balance_sheet", "MINI", line_item="long_term_debt", fiscal_year=2025)
    assert annual["status"] == "not_reported"
    not_assigned = "us-gaap:SeniorNotes on the balance sheet of 2026-03-31 is not assigned"
    assert debt_in_the_first_quarter(store) == {("Q", "unmapped", not_assigned), ("TTM", "unmapped", not_assigned)}
    assert net_debt(store, "Q") == net_debt(store, "TTM") == (None, "")


def test_a_quarter_whose_report_could_not_be_read_is_not_marked(context_mini, mini_sec):
    _add_first_quarter_of_2026(mini_sec)
    (mini_sec / FIRST_QUARTER_ACCESSION / "index.json").write_text(json.dumps({"directory": {"item": []}}))
    store = _collect_a_company_without_debt(context_mini, mini_sec)
    no_balance_sheet = "no filed balance sheet for 2026-03-31 to check"
    assert debt_in_the_first_quarter(store) == {
        ("Q", "unmapped", no_balance_sheet), ("TTM", "unmapped", no_balance_sheet)}
    assert net_debt(store, "Q") == (None, "")


DEBT_UNDER_OTHER_TAGS = {"LongTermDebtCurrent": "CommercialPaper", "LongTermDebtNoncurrent": "SeniorNotes"}


def test_debt_assigned_to_other_liabilities_is_never_counted_as_no_debt(context_mini, mini_sec):
    _reword(mini_sec / MINI_ACCESSION, DEBT_UNDER_OTHER_TAGS)
    _reword(mini_sec / "company_facts.json", DEBT_UNDER_OTHER_TAGS)
    collect_company(context_mini, ticker="MINI")
    store = context_mini.store()
    save_mapping(store, "MINI", LineItemMapping("short_term_investments", BILLS, None, None, "agent"))
    save_mapping(store, "MINI", LineItemMapping(
        "other_liabilities", "us-gaap:SeniorNotes + us-gaap:CommercialPaper", None, None, "agent"))
    receipt = collect_company(context_mini, ticker="MINI")
    assert check(receipt, "balance_sheet_coverage", 2025).status == "pass"
    assert status(receipt, "goodwill") == "not_reported"
    assert status(receipt, "long_term_debt") == status(receipt, "current_debt") == "unmapped"
    debt = store.rows("balance_sheet", "MINI", fiscal_year=2025, line_item="long_term_debt")
    assert [(row["value"], row["detail"]) for row in debt] == [
        (None, 'the line "Current portion of long-term debt" is assigned to other_liabilities and reads as debt; '
               "assign it to a debt line item")]
    [net_debt_2025] = store.rows("metrics", "MINI", metric="net_debt", fiscal_year=2025, period_type="FY")
    assert (net_debt_2025["value"], net_debt_2025["inputs_not_reported"]) == (None, "")


def test_growth_figures_reach_the_metrics_table(collected_mini):
    [row] = collected_mini.store().rows(
        "metrics", "MINI", metric="revenue_growth_pct", fiscal_year=2025, period_type="FY")
    assert row["value"] is not None


def test_a_stored_breakdown_that_does_not_add_up_fails_a_check_the_receipt_states_without_figures(collected_mini):
    save_breakdown(collected_mini.store(), "MINI", Breakdown(
        "segments", "revenue", (NORTH, BreakdownMember("East", ("mini:EastMember",))), 2025, None))
    receipt = collect_company(collected_mini, ticker="MINI")
    assert check(receipt, "breakdown:segments", 2025).detail == "the members no longer add up to revenue"
    assert receipt.status == "complete_with_gaps"
    [stored] = collected_mini.store().rows("checks", "MINI", name="breakdown:segments")
    assert (stored["status"], stored["detail"]) == ("fail", "members add up to 0 against revenue of 0 in 2025 (millions)")
    assert collected_mini.store().rows("breakdown_figures", "MINI") == []


NORTH, SOUTH = BreakdownMember("North", ("mini:NorthMember",)), BreakdownMember("South", ("mini:SouthMember",))
SETTLED_SEGMENTS = Breakdown("segments", "revenue", (NORTH, SOUTH), 2025, None)
AGENT_SEGMENTS = Breakdown("segments", "revenue", (
    BreakdownMember("Northern", NORTH.tags), BreakdownMember("Southern", SOUTH.tags)), 2025, None)


def stored_breakdowns(context):
    with closing(context.read_store()) as store:
        return store.breakdowns("MINI")


def breakdown_figures(context):
    with closing(context.read_store()) as store:
        return [(each.fiscal_year, each.member, each.value) for each in store.breakdown_figures("MINI")]


def save_during_the_collection(monkeypatch, save):
    real = collecting.with_breakdowns

    def saving_first(derived, breakdowns):
        save()
        return real(derived, breakdowns)

    monkeypatch.setattr(collecting, "with_breakdowns", saving_first)


def test_a_collection_saves_the_breakdown_its_axis_settles(context_mini):
    receipt = collect_company(context_mini, ticker="MINI")
    assert stored_breakdowns(context_mini) == [SETTLED_SEGMENTS]
    assert breakdown_figures(context_mini) == [(2025, "North", 700.0), (2025, "South", 300.0)]
    assert check(receipt, "breakdown:segments", 2025).status == "pass"


def test_the_receipt_names_the_chosen_breakdowns(context_mini):
    receipt = collect_company(context_mini, ticker="MINI")
    assert receipt.chosen_breakdowns == receipt.to_dict()["chosen_breakdowns"] == ["segments"]


def test_a_second_collection_chooses_nothing_new(context_mini):
    collect_company(context_mini, ticker="MINI")
    assert collect_company(context_mini, ticker="MINI").chosen_breakdowns == []
    assert stored_breakdowns(context_mini) == [SETTLED_SEGMENTS]
    assert breakdown_figures(context_mini) == [(2025, "North", 700.0), (2025, "South", 300.0)]


def test_a_collection_keeps_the_breakdown_an_agent_saved(context_mini):
    collect_company(context_mini, ticker="MINI")
    context_mini.store().replace_breakdowns("MINI", "segments", [AGENT_SEGMENTS])
    assert collect_company(context_mini, ticker="MINI").chosen_breakdowns == []
    assert stored_breakdowns(context_mini) == [AGENT_SEGMENTS]
    assert breakdown_figures(context_mini) == [(2025, "Northern", 700.0), (2025, "Southern", 300.0)]


def test_a_breakdown_saved_meanwhile_wins_and_the_collection_still_writes(context_mini, monkeypatch):
    with closing(context_mini.store()) as store:
        store.upsert_company(Company("MINI", "0000000002", "Mini Corp", "1231"), COLLECTED_AT)
    save_during_the_collection(monkeypatch, lambda: save_breakdown(context_mini.store(), "MINI", AGENT_SEGMENTS))
    receipt = collect_company(context_mini, ticker="MINI")
    assert (receipt.status, receipt.chosen_breakdowns) == ("complete_with_gaps", [])
    assert stored_breakdowns(context_mini) == [AGENT_SEGMENTS]
    assert breakdown_figures(context_mini) == [(2025, "Northern", 700.0), (2025, "Southern", 300.0)]
    assert context_mini.store().rows("income_statement", "MINI")
    assert [source["endpoint"] for source in receipt.sources].count("company facts") == 1


def test_a_mapping_saved_meanwhile_leaves_the_chosen_breakdown(context_mini, monkeypatch):
    with closing(context_mini.store()) as store:
        store.upsert_company(Company("MINI", "0000000002", "Mini Corp", "1231"), COLLECTED_AT)
    save_during_the_collection(monkeypatch, lambda: save_mapping(context_mini.store(), "MINI", LineItemMapping(
        "short_term_investments", BILLS, None, None, "agent")))
    receipt = collect_company(context_mini, ticker="MINI")
    assert receipt.chosen_breakdowns == ["segments"]
    assert status(receipt, "short_term_investments") == "resolved"
    assert stored_breakdowns(context_mini) == [SETTLED_SEGMENTS]


def test_a_chosen_breakdown_that_no_longer_adds_up_when_written_is_not_saved(context_mini, monkeypatch):
    with closing(context_mini.store()) as store:
        store.upsert_company(Company("MINI", "0000000002", "Mini Corp", "1231"), COLLECTED_AT)
    save_during_the_collection(monkeypatch, lambda: save_mapping(context_mini.store(), "MINI", LineItemMapping(
        "revenue", "us-gaap:CostOfRevenue", None, None, "agent")))
    receipt = collect_company(context_mini, ticker="MINI")
    assert (receipt.status, receipt.chosen_breakdowns) == ("complete_with_gaps", [])
    assert stored_breakdowns(context_mini) == [] == breakdown_figures(context_mini)


def test_a_collection_without_a_stored_breakdown_stores_no_breakdown_figures(context_mini, mini_sec):
    _set_filed(mini_sec, "us-gaap:Revenues", "d-2025-north", 650)
    assert collect_company(context_mini, ticker="MINI").chosen_breakdowns == []
    assert stored_breakdowns(context_mini) == breakdown_figures(context_mini) == []
    derived = derive_company(context_mini, ticker="MINI")
    assert derived.breakdown_figures == [] and derived.breakdown_failures == {}
    assert not any(c.name.startswith("breakdown:") for c in derived.checks)


def stored_quarter_labels(context):
    rows = context.store().rows("quarters", "MINI", line_item="revenue", period_type="Q")
    return sorted((row["fiscal_year"], row["fiscal_quarter"]) for row in rows)


def quarters_requested(context, monkeypatch):
    requested = []
    real = derivation.quarterly_values

    def spy(**kwargs):
        requested.append(kwargs["quarters"])
        return real(**kwargs)

    monkeypatch.setattr(derivation, "quarterly_values", spy)
    collect_company(context, ticker="MINI")
    return requested


@pytest.mark.parametrize("years, kept", [(1, 12), (2, 12), (3, 12), (4, 16), (10, 40)])
def test_a_window_keeps_four_quarters_a_year_and_never_fewer_than_twelve(context_mini, monkeypatch, years, kept):
    assert set(quarters_requested(replace(context_mini, years=years), monkeypatch)) == {kept}


def test_a_one_year_window_drops_no_stored_quarter(context_mini, monkeypatch):
    collect_company(context_mini, ticker="MINI")
    every_quarter = stored_quarter_labels(context_mini)
    assert every_quarter
    one_year = replace(context_mini, years=1)
    collect_company(one_year, ticker="MINI")
    assert stored_quarter_labels(one_year) == every_quarter
