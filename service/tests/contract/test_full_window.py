from collections import defaultdict
from contextlib import closing
from dataclasses import replace
from datetime import date

import pytest

from live_context import postgres_live_context
from research_data.domain.expressions import concepts
from research_data.domain.periods import is_annual
from research_data.domain.records import Period
from research_data.usecases.collect_company import collect_company
from research_data.usecases.context import ServiceContext

FULL_WINDOW_YEARS = 10
STATEMENT_TABLES = ("income_statement", "balance_sheet", "cash_flow")

pytestmark = pytest.mark.live


@pytest.fixture(scope="module")
def full_window_context(live_context, tmp_path_factory) -> ServiceContext:
    return postgres_live_context(replace(live_context, years=FULL_WINDOW_YEARS), tmp_path_factory.mktemp("documents"), "_window")


@pytest.fixture(scope="module", params=["AAPL", "COST", "NKE", "NFLX"])
def collected(request, full_window_context):
    ticker = request.param
    receipt = collect_company(full_window_context, ticker=ticker)
    assert receipt.status != "failed", receipt.reason
    with closing(full_window_context.read_store()) as store:
        tables = {name: store.rows(name, ticker) for name in (*STATEMENT_TABLES, "quarters", "checks", "facts",
                                                              "filed_statement")}
    return receipt, tables


def _own_annual_revenue_ends(tables) -> dict[int, date]:
    accessions = {row["fiscal_year"]: row["accession"] for row in tables["filed_statement"]}
    claimed = {
        row["fiscal_year"]: set(concepts(row["expression"]))
        for row in tables["income_statement"] if row["line_item"] == "revenue" and row["expression"]
    }
    ends: dict[int, list[date]] = defaultdict(list)
    for fact in tables["facts"]:
        if fact["period_start"] is None:
            continue
        period = Period(date.fromisoformat(fact["period_start"]), date.fromisoformat(fact["period_end"]))
        for fiscal_year, accession in accessions.items():
            if fact["accession"] == accession and fact["concept"] in claimed.get(fiscal_year, ()) and is_annual(period):
                ends[fiscal_year].append(period.end)
    return {fiscal_year: max(year_ends) for fiscal_year, year_ends in ends.items()}


def test_no_filing_is_skipped(collected):
    receipt, _ = collected
    assert receipt.skipped_filings == []


def test_trailing_twelve_month_revenue_has_a_value(collected):
    _, tables = collected
    [trailing] = [row for row in tables["quarters"] if row["line_item"] == "revenue" and row["period_type"] == "TTM"]
    assert trailing["value"] is not None, trailing["detail"]


def test_each_stored_quarter_label_is_one_period(collected):
    _, tables = collected
    quarters = [row for row in tables["quarters"] if row["period_type"] == "Q"]
    ends_by_label: dict[tuple[int, int], set[str]] = defaultdict(set)
    for row in quarters:
        ends_by_label[(row["fiscal_year"], row["fiscal_quarter"])].add(row["period_end"])
    assert {label: ends for label, ends in ends_by_label.items() if len(ends) > 1} == {}
    rows_by_item_and_label = defaultdict(int)
    for row in quarters:
        rows_by_item_and_label[(row["line_item"], row["fiscal_year"], row["fiscal_quarter"])] += 1
    assert max(rows_by_item_and_label.values()) == 1


def test_every_annual_row_ends_on_its_own_annual_reports_revenue_period(collected):
    _, tables = collected
    own_ends = _own_annual_revenue_ends(tables)
    ends_by_year: dict[int, set[date]] = defaultdict(set)
    for table in STATEMENT_TABLES:
        for row in tables[table]:
            ends_by_year[row["fiscal_year"]].add(date.fromisoformat(row["period_end"]))
    assert {year: ends for year, ends in ends_by_year.items() if len(ends) != 1} == {}
    year_ends = {year: next(iter(ends)) for year, ends in sorted(ends_by_year.items())}
    assert own_ends
    assert {year: (end, own_ends[year]) for year, end in year_ends.items()
            if year in own_ends and end != own_ends[year]} == {}
    assert list(year_ends.values()) == sorted(set(year_ends.values()))


def test_every_year_with_a_parsed_annual_report_had_its_values_compared(collected):
    _, tables = collected
    parsed_years = {row["fiscal_year"] for row in tables["filed_statement"]}
    unchecked = sorted(
        row["fiscal_year"] for row in tables["checks"]
        if row["name"] == "value_agreement" and row["status"] == "not_checked" and row["fiscal_year"] in parsed_years
    )
    assert unchecked == []


def test_a_line_is_not_reported_only_in_a_year_whose_balance_sheet_is_fully_assigned(collected):
    _, tables = collected
    covered_years = {
        row["fiscal_year"] for row in tables["checks"]
        if row["name"] == "balance_sheet_coverage" and row["status"] == "pass"
    }
    not_reported = [row for row in tables["balance_sheet"] if row["status"] == "not_reported"]
    assert [(row["line_item"], row["fiscal_year"]) for row in not_reported
            if row["fiscal_year"] not in covered_years] == []
    assert all(row["value"] is None for row in not_reported)


def _diluted_shares(tables, period_type: str) -> list[dict]:
    return [row for row in tables["quarters"]
            if row["line_item"] == "diluted_shares" and row["period_type"] == period_type]


def test_quarterly_diluted_shares_are_on_one_basis(collected):
    _, tables = collected
    values = [row["value"] for row in _diluted_shares(tables, "Q") if row["value"] is not None]
    assert values and max(values) / min(values) < 2, _diluted_shares(tables, "Q")


def test_trailing_diluted_shares_have_a_value(collected):
    _, tables = collected
    [trailing] = _diluted_shares(tables, "TTM")
    assert trailing["value"] is not None, trailing["detail"]
