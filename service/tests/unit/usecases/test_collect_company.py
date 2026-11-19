import json
import shutil
from collections import Counter

from research_data.domain.records import LineItemMapping
from research_data.usecases.collect_company import collect_company

MINI_ACCESSION = "0000000000-26-000001"


def status(receipt, item):
    return next(line.status for line in receipt.line_items if line.name == item)


def check(receipt, name, year):
    return next(c for c in receipt.checks if c.name == name and c.fiscal_year == year)


def test_mini_company_collects_with_gaps(context_mini):
    receipt = collect_company(context_mini, subject="MINI", ticker="MINI")
    assert receipt.status == "complete_with_gaps"
    assert status(receipt, "revenue") == "resolved" and status(receipt, "operating_income") == "unmapped"
    assert "data" not in receipt.to_dict() and "rows" not in receipt.to_dict()


def test_sec_failure_returns_a_failed_receipt_and_keeps_the_database(context_mini):
    collect_company(context_mini, subject="MINI", ticker="MINI")
    before = context_mini.store("MINI").rows("income_statement", "MINI")
    context_mini.sec.fail_on = {"mini-20251231_htm.xml"}
    receipt = collect_company(context_mini, subject="MINI", ticker="MINI")
    assert receipt.status == "failed" and "503" in receipt.reason
    assert context_mini.store("MINI").rows("income_statement", "MINI") == before


def test_unknown_ticker_fails_with_a_reason(context_mini):
    assert collect_company(context_mini, subject="MINI", ticker="NOPE").reason == "NOPE is not a ticker the SEC lists"


def test_stored_agent_mapping_is_reapplied_on_the_next_collection(context_mini):
    collect_company(context_mini, subject="MINI", ticker="MINI")
    context_mini.store("MINI").add_mapping("MINI", LineItemMapping(
        "operating_income", "us-gaap:GrossProfit - us-gaap:SellingGeneralAndAdministrativeExpense", None, None, "agent"))
    receipt = collect_company(context_mini, subject="MINI", ticker="MINI")
    assert status(receipt, "operating_income") == "computed"
    assert [m.origin for m in context_mini.store("MINI").mappings("MINI")] == ["agent"]


def test_a_peer_is_stored_in_the_subjects_file(context_mini):
    collect_company(context_mini, subject="NKE", ticker="MINI")
    assert context_mini.store("NKE").rows("companies")[0]["role"] == "peer"


def test_the_subject_is_stored_with_its_collection_time(context_mini):
    collect_company(context_mini, subject="MINI", ticker="MINI")
    [company] = context_mini.store("MINI").rows("companies")
    assert company["role"] == "subject" and company["collected_at"] == context_mini.now().isoformat()


def test_receipt_describes_the_company_periods_and_sources(context_mini):
    receipt = collect_company(context_mini, subject="MINI", ticker="MINI")
    assert receipt.company == {"ticker": "MINI", "name": "Mini Corp", "sec_identifier": "0000000002",
                               "fiscal_year_end": "1231"}
    assert receipt.periods == {"annual": [2024, 2025], "quarterly": ["FY2024Q4", "FY2025Q4"],
                               "latest_period_end": "2025-12-31"}
    assert [source["endpoint"] for source in receipt.sources] == [
        "ticker list", "submissions", "company facts", f"filing {MINI_ACCESSION}"]
    assert {source["retrieved_at"] for source in receipt.sources} == {context_mini.now().isoformat()}
    assert receipt.reason is None


def test_gaps_name_the_years_affected(context_mini):
    receipt = collect_company(context_mini, subject="MINI", ticker="MINI")
    [line] = [line for line in receipt.line_items if line.name == "operating_income"]
    assert line.detail == "unmapped in 2024, 2025"
    assert next(line.detail for line in receipt.line_items if line.name == "revenue") == ""


def test_receipt_lists_latest_year_checks_and_earlier_failures(context_mini):
    receipt = collect_company(context_mini, subject="MINI", ticker="MINI")
    assert {c.fiscal_year for c in receipt.checks if c.status != "fail"} == {2025}
    assert check(receipt, "balance_sheet_coverage", 2024).status == "fail"


def test_checks_summary_counts_every_stored_check_by_status(context_mini):
    receipt = collect_company(context_mini, subject="MINI", ticker="MINI")
    stored = context_mini.store("MINI").rows("checks", "MINI")
    assert receipt.checks_summary == dict(Counter(row["status"] for row in stored))
    assert sum(receipt.checks_summary.values()) == len(stored) > len(receipt.checks)


def test_receipt_dict_is_json_and_holds_no_figures(context_mini):
    receipt = collect_company(context_mini, subject="MINI", ticker="MINI")
    data = json.loads(json.dumps(receipt.to_dict()))
    assert set(data) == {"status", "company", "periods", "line_items", "checks", "checks_summary",
                         "sources", "reason"}
    assert all(set(line) == {"name", "status", "detail"} for line in data["line_items"])
    assert all(set(c) == {"name", "fiscal_year", "status", "detail"} for c in data["checks"])


def test_filed_rows_and_segment_figures_reach_the_store(context_mini):
    collect_company(context_mini, subject="MINI", ticker="MINI")
    store = context_mini.store("MINI")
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
    receipt = collect_company(context_mini, subject="MINI", ticker="MINI")
    store = context_mini.store("MINI")
    assert receipt.sources[-1]["endpoint"] == f"filing {quarterly_accession}"
    assert {row["fiscal_year"] for row in store.rows("filed_statement", "MINI", accession=quarterly_accession)} == {2026}
    assert [row["form"] for row in store.rows("filings", "MINI")] == ["10-K", "10-Q"]


def test_only_facts_behind_found_values_are_stored(context_mini):
    collect_company(context_mini, subject="MINI", ticker="MINI")
    concepts = {row["concept"] for row in context_mini.store("MINI").rows("facts", "MINI")}
    assert "us-gaap:Revenues" in concepts and "mini:TreasuryBillsCurrent" not in concepts


def test_a_filing_without_structured_data_is_skipped(context_mini, mini_sec):
    index_path = mini_sec / MINI_ACCESSION / "index.json"
    index = json.loads(index_path.read_text())
    index["directory"]["item"] = [i for i in index["directory"]["item"] if i["name"] != "mini-20251231_htm.xml"]
    index_path.write_text(json.dumps(index))
    receipt = collect_company(context_mini, subject="MINI", ticker="MINI")
    assert receipt.status == "complete_with_gaps"
    assert check(receipt, "balance_sheet_coverage", 2025).status == "not_checked"
    assert context_mini.store("MINI").rows("filed_statement", "MINI") == []


def test_a_malformed_payload_fails_and_writes_nothing(context_mini, mini_sec):
    (mini_sec / "company_facts.json").write_text("{}")
    receipt = collect_company(context_mini, subject="MINI", ticker="MINI")
    assert receipt.status == "failed" and receipt.reason == "company facts payload is missing facts"
    assert context_mini.store("MINI").rows("companies") == []


def test_a_company_without_an_annual_report_fails(context_mini, mini_sec):
    facts_path = mini_sec / "company_facts.json"
    facts_path.write_text(facts_path.read_text().replace('"10-K"', '"10-Q"'))
    receipt = collect_company(context_mini, subject="MINI", ticker="MINI")
    assert receipt.status == "failed" and receipt.reason == "MINI files no annual report on form 10-K"
