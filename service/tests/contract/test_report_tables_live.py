import json
import re
from dataclasses import replace
from datetime import date, timedelta
from pathlib import Path

import pytest

from disk_context import disk_context
from research_data.parse.sec_json import find_company, parse_filings
from research_data.usecases.breakdowns import propose_breakdown
from research_data.usecases.collect_company import collect_company
from research_data.usecases.context import ServiceContext
from research_data.usecases.documents import ANNUAL_REPORTS_KEPT, collect_documents
from research_data.usecases.prices import collect_price
from research_data.usecases.projections import compute_projections
from research_data.usecases.read import read_data
from research_data.usecases.report_tables import (
    PROJECTION_CASE_TABLE,
    QUARTER_TABLE,
    TABLE_NAMES,
    check_report,
    place_tables,
    read_table,
)
from research_data.usecases.web_documents import save_web_document
from test_ten_companies import TEN_COMPANIES

pytestmark = pytest.mark.live

FULL_WINDOW_YEARS = 10
REVENUE_CONCEPT = "us-gaap:RevenueFromContractWithCustomerExcludingAssessedTax"
BUSINESS_SEGMENTS_AXIS = "us-gaap:StatementBusinessSegmentsAxis"
CORPORATE_MEMBER = "us-gaap:CorporateNonSegmentMember"
UNSTORED_BREAKDOWNS = {"revenue_by_region", "revenue_by_product", "revenue_by_channel"}
SHARED_TABLES = tuple(name for name in TABLE_NAMES if not name.startswith("revenue_by_"))
PROJECTION_TABLES = ("projection_assumptions", PROJECTION_CASE_TABLE, "projection_summary")
PROJECTED_CASE = "base"
CASE_ASSUMPTIONS = {
    "bull": {"revenue_growth_pct_year1": 12.0, "revenue_growth_pct_year5": 9.0, "net_margin_pct_year1": 12.0,
             "net_margin_pct_year5": 14.0, "fcf_margin_pct_year1": 11.0, "fcf_margin_pct_year5": 13.0,
             "share_count_change_pct": -1.5, "dividend_per_share_year1": 1.5, "dividend_growth_pct": 8.0,
             "pe_year5": 28.0},
    "base": {"revenue_growth_pct_year1": 7.0, "revenue_growth_pct_year5": 5.0, "net_margin_pct_year1": 10.0,
             "net_margin_pct_year5": 11.0, "fcf_margin_pct_year1": 9.0, "fcf_margin_pct_year5": 10.0,
             "share_count_change_pct": -0.5, "dividend_per_share_year1": 1.5, "dividend_growth_pct": 5.0,
             "pe_year5": 22.0},
    "bear": {"revenue_growth_pct_year1": 2.0, "revenue_growth_pct_year5": 1.0, "net_margin_pct_year1": 8.0,
             "net_margin_pct_year5": 7.0, "fcf_margin_pct_year1": 7.0, "fcf_margin_pct_year5": 6.0,
             "share_count_change_pct": 0.5, "dividend_per_share_year1": 1.5, "dividend_growth_pct": 0.0,
             "pe_year5": 15.0},
}
NO_PROJECTIONS = "no projections are stored for"
TAG_NAME = re.compile(r"\b[a-z][a-z0-9-]*:[A-Za-z]")
NIKE_TRANSCRIPT = ("https://s1.q4cdn.com/806093406/files/doc_financials/2026/q4/"
                   "NIKE-Inc-Q4FY26-OFFICIAL-Transcript_-FINAL.pdf")
MINIMUM_NOTES_WORDS = 2_000
EXECUTIVE_CHANGE_ITEM = "5.02"
NIKE_FISCAL_2026 = "FY2026"
MILLIONS = re.compile(r"-?\d{1,3}(,\d{3})*")
PERCENT = re.compile(r"-?\d[\d,]*\.\d%")
SBC_SHARE = "Stock-based compensation (as a share of revenue)"
GROSS_MARGIN = "Gross margin (gross profit as a share of revenue)"
RECENT_DAYS = 2 * 365 - 30


@pytest.fixture(scope="module")
def full_window_context(live_context, tmp_path_factory) -> ServiceContext:
    return disk_context(tmp_path_factory.mktemp("report-tables"), replace(live_context, years=FULL_WINDOW_YEARS))


def latest_annual_report(context: ServiceContext, ticker: str) -> dict:
    return max((row for row in read_data(context, subject=ticker, table="filings", ticker=ticker)
                if row["form"] == "10-K"), key=lambda row: row["filed"])


def nike_segment_members(context: ServiceContext) -> list[dict]:
    report = latest_annual_report(context, "NKE")
    rows = [row for row in read_data(context, subject="NKE", table="segments", ticker="NKE",
                                     filters={"accession": report["accession"], "concept": REVENUE_CONCEPT,
                                              "period_end": report["period_end"]})]
    members = []
    for row in rows:
        dimensions = json.loads(row["dimensions"])
        axes = [axis for axis, _, _ in dimensions]
        if axes == [BUSINESS_SEGMENTS_AXIS]:
            [(_, tag, label)] = dimensions
            members.append({"name": label, "tags": [tag]})
        elif any(tag == CORPORATE_MEMBER for _, tag, _ in dimensions):
            members.append({"name": "Corporate", "tags": [tag for _, tag, _ in dimensions]})
    return members


def latest_quarter(context: ServiceContext, ticker: str) -> str:
    quarters = read_data(context, subject=ticker, table="quarters", ticker=ticker, filters={"period_type": "Q"})
    year, number = max((row["fiscal_year"], row["fiscal_quarter"]) for row in quarters)
    return f"FY{year}Q{number}"


def table_spec(context: ServiceContext, ticker: str, name: str) -> str:
    if name == QUARTER_TABLE:
        return f"{name} {latest_quarter(context, ticker)}"
    return f"{name} {PROJECTED_CASE}" if name == PROJECTION_CASE_TABLE else name


def store_projection_cases(context: ServiceContext, ticker: str) -> list[str]:
    price = collect_price(context, subject=ticker, ticker=ticker)
    if price["status"] == "failed":
        return [price["reason"]]
    results = [compute_projections(context, subject=ticker, case=case, stage="proposed", assumptions=assumptions)
               for case, assumptions in CASE_ASSUMPTIONS.items()]
    return [reason for result in results for reason in result.reasons]


def assert_the_projection_tables_refuse(context: ServiceContext, ticker: str) -> None:
    for name in PROJECTION_TABLES:
        with pytest.raises(ValueError, match=NO_PROJECTIONS):
            read_table(context, subject=ticker, table=table_spec(context, ticker, name))


def cells(line: str) -> list[str]:
    return [cell.strip() for cell in line.strip().strip("|").split("|")]


def last_cell(markdown: str, row_label: str) -> str:
    row = next(line for line in markdown.splitlines() if line.startswith(f"| {row_label} |"))
    return cells(row)[-1]


def cell(markdown: str, row_label: str, column: str) -> str:
    lines = markdown.splitlines()
    header = next(cells(line) for line in lines if line.startswith("| "))
    row = next(cells(line) for line in lines if line.startswith(f"| {row_label} |"))
    return row[header.index(column)]


def test_nike_keeps_every_quarter_of_its_window_and_the_oldest_still_builds(full_window_context):
    context = full_window_context
    receipt = collect_company(context, subject="NKE", ticker="NKE")
    assert receipt.status != "failed", receipt.reason
    revenues = read_data(context, subject="NKE", table="quarters", ticker="NKE",
                         filters={"period_type": "Q", "line_item": "revenue"})
    stored = {(row["fiscal_year"], row["fiscal_quarter"]) for row in read_data(
        context, subject="NKE", table="quarters", ticker="NKE", filters={"period_type": "Q"})}
    assert len(stored) > 12
    year, number = min((row["fiscal_year"], row["fiscal_quarter"]) for row in revenues if row["value"] is not None)
    table = read_table(context, subject="NKE", table=f"{QUARTER_TABLE} FY{year}Q{number}")
    assert table["markdown"]


def test_nike_segments_add_up_and_every_table_builds(full_window_context):
    context = full_window_context
    receipt = collect_company(context, subject="NKE", ticker="NKE")
    assert receipt.status != "failed", receipt.reason
    members = nike_segment_members(context)
    assert {member["name"] for member in members} >= {"Converse Segment", "Corporate"}
    assert len(members) == 3, members

    whole_window = propose_breakdown(context, subject="NKE", ticker="NKE", name="segments", members=members)
    assert not whole_window.accepted and whole_window.reasons
    latest_year = max(row["fiscal_year"] for row in read_data(
        context, subject="NKE", table="income_statement", ticker="NKE", filters={"line_item": "revenue"}))
    proposal = propose_breakdown(context, subject="NKE", ticker="NKE", name="segments", members=members,
                                 fiscal_year_from=latest_year)
    assert proposal.accepted, proposal.reasons
    [revenue] = read_data(context, subject="NKE", table="income_statement", ticker="NKE",
                          filters={"line_item": "revenue", "fiscal_year": latest_year})
    assert sum(proposal.values[latest_year].values()) == pytest.approx(revenue["value"], rel=1e-3)

    assert store_projection_cases(context, "NKE") == []
    for name in TABLE_NAMES:
        spec = table_spec(context, "NKE", name)
        if name in UNSTORED_BREAKDOWNS:
            with pytest.raises(ValueError, match="no breakdown named"):
                read_table(context, subject="NKE", table=spec)
            continue
        markdown = read_table(context, subject="NKE", table=spec)["markdown"]
        assert not TAG_NAME.search(markdown), (spec, markdown)

    income = read_table(context, subject="NKE", table="income_statement")["markdown"]
    assert cell(income, "Revenue", NIKE_FISCAL_2026) == "46,398"
    assert cell(income, GROSS_MARGIN, NIKE_FISCAL_2026) == "42.9%"
    cash_flow = read_table(context, subject="NKE", table="cash_flow")["markdown"]
    assert PERCENT.fullmatch(cell(cash_flow, SBC_SHARE, NIKE_FISCAL_2026)), cash_flow
    segments = read_table(context, subject="NKE", table="revenue_by_segment")["markdown"]
    brand = max(proposal.values[latest_year].items(), key=lambda member: member[1])[0]
    prose = (f"Revenue was ${last_cell(income, 'Revenue')} million in fiscal {latest_year}, and "
             f"{brand} made up {last_cell(segments, f'{brand}, share of total revenue')} of it.")
    report = Path("tickers/NKE/financials.md")
    (context.workspace / report).write_text(
        f"# Financials\n\n{prose}\n\n<!-- table: income_statement -->\n<!-- end table -->\n\n"
        "<!-- table: revenue_by_segment -->\n<!-- end table -->\n", encoding="utf-8")
    placed = place_tables(context, subject="NKE", report=report.as_posix())
    assert placed["placed"] == ["income_statement", "revenue_by_segment"] and placed["problems"] == []
    assert check_report(context, subject="NKE", report=report.as_posix()) == {
        "report": report.as_posix(), "status": "pass", "findings": []}


@pytest.mark.parametrize("ticker", TEN_COMPANIES)
def test_every_shared_table_builds_for_ten_companies(live_context, ticker):
    receipt = collect_company(live_context, subject=ticker, ticker=ticker)
    assert receipt.status != "failed", receipt.reason
    refusals = store_projection_cases(live_context, ticker)
    if refusals:
        assert_the_projection_tables_refuse(live_context, ticker)
    for name in SHARED_TABLES:
        if refusals and name in PROJECTION_TABLES:
            continue
        spec = table_spec(live_context, ticker, name)
        markdown = read_table(live_context, subject=ticker, table=spec)["markdown"]
        assert not TAG_NAME.search(markdown), (spec, markdown)
    income = read_table(live_context, subject=ticker, table="income_statement")["markdown"]
    cash_flow = read_table(live_context, subject=ticker, table="cash_flow")["markdown"]
    assert MILLIONS.fullmatch(last_cell(income, "Revenue")), income
    assert PERCENT.fullmatch(last_cell(income, GROSS_MARGIN)) or last_cell(income, GROSS_MARGIN) == "—", income
    assert PERCENT.fullmatch(last_cell(cash_flow, SBC_SHARE)), cash_flow


def test_a_published_transcript_pdf_is_saved_as_text(live_context):
    collect_company(live_context, subject="NKE", ticker="NKE")
    answer = save_web_document(live_context, subject="NKE", ticker="NKE", url=NIKE_TRANSCRIPT,
                               name="q4-fy2026-call")
    assert answer["saved"] is True, answer["reason"]
    assert answer["words"] > 1000
    text = (live_context.workspace / answer["path"]).read_text(encoding="utf-8")
    assert len(text.split()) == answer["words"]


@pytest.fixture(scope="module")
def nike_documents(live_context) -> dict:
    receipt = collect_documents(live_context, subject="NKE", ticker="NKE")
    assert receipt.status != "failed", receipt.reason
    return receipt.to_dict()


def test_an_annual_report_yields_notes_of_a_believable_size(live_context, nike_documents):
    notes = [document for document in nike_documents["written"] if document["kind"] == "annual_report_notes"]
    assert len(notes) == 2, nike_documents["missing"]
    for document in notes:
        words = len((live_context.workspace / document["path"]).read_text(encoding="utf-8").split())
        assert words > MINIMUM_NOTES_WORDS, (document["path"], words)


MINIMUM_SECTION_WORDS = {"annual_report_notes": MINIMUM_NOTES_WORDS, "annual_report_business": 1_000,
                         "annual_report_management_discussion": 1_000}
ALWAYS_SAVED = {"annual_report_business", "annual_report_management_discussion"}
TWO_PART_HEADINGS = {"AMZN", "COST", "NOW"}


@pytest.mark.parametrize("ticker", TEN_COMPANIES)
def test_each_annual_report_yields_its_long_sections_or_names_them_missing(live_context, ticker):
    receipt = collect_documents(live_context, subject=ticker, ticker=ticker)
    assert receipt.status != "failed", receipt.reason
    for kind, minimum in MINIMUM_SECTION_WORDS.items():
        saved = [document for document in receipt.written if document["kind"] == kind]
        section = kind.removeprefix("annual_report_")
        missing = [entry for entry in receipt.missing if entry.startswith(f"{section} of the ")]
        assert len(saved) + len(missing) == ANNUAL_REPORTS_KEPT, (kind, saved, receipt.missing)
        if kind in ALWAYS_SAVED:
            assert missing == [], (kind, missing)
        for document in saved:
            words = len((live_context.workspace / document["path"]).read_text(encoding="utf-8").split())
            assert words > minimum, (document["path"], words)
    if ticker in TWO_PART_HEADINGS:
        assert [entry for entry in receipt.missing if " annual report" in entry] == [], receipt.missing


def test_executive_changes_are_saved_when_the_company_filed_any(live_context, nike_documents):
    sec = live_context.sec
    cik, _ = find_company(sec.company_tickers(), "NKE")
    since = date.today() - timedelta(days=RECENT_DAYS)
    filed = [filing for filing in parse_filings(sec.submissions(cik))
             if filing.form == "8-K" and EXECUTIVE_CHANGE_ITEM in filing.items.split(",") and filing.filed > since]
    changes = [document for document in nike_documents["written"] if document["kind"] == "executive_change"]
    unread = [missing for missing in nike_documents["missing"] if missing.startswith("executive change for")]
    if filed:
        assert changes, nike_documents["missing"]
    assert len(changes) + len(unread) >= len(filed)
    for document in changes:
        assert (live_context.workspace / document["path"]).read_text(encoding="utf-8").strip()
