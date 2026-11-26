import pytest

from research_data.domain.line_items import REGISTRY
from research_data.usecases.collect_company import collect_company

STATEMENT_VIEWS = {"income": "income_statement", "balance": "balance_sheet", "cash_flow": "cash_flow"}


def status(receipt, item):
    return next(line.status for line in receipt.line_items if line.name == item)


def check(receipt, name, year):
    return next(c for c in receipt.checks if c.name == name and c.fiscal_year == year)


def fy(store, item, year):
    view = STATEMENT_VIEWS[REGISTRY[item].statement]
    [row] = store.rows(view, "NKE", line_item=item, fiscal_year=year)
    return row["value"]


def metric(store, name, year):
    [row] = store.rows("metrics", "NKE", metric=name, period_type="FY", fiscal_year=year)
    return row["value"]


def test_nike_fy2026_figures(sqlite_context_nike):
    receipt = collect_company(sqlite_context_nike, subject="NKE", ticker="NKE")
    rows = sqlite_context_nike.store("NKE")
    assert fy(rows, "revenue", 2026) == 46_398e6
    assert fy(rows, "short_term_investments", 2026) == 1_464e6
    assert fy(rows, "total_liabilities", 2026) is None
    assert metric(rows, "net_debt", 2026) == -1_085e6
    assert status(receipt, "operating_income") == "unmapped"
    assert check(receipt, "balance_sheet_coverage", 2026).status == "fail"


def test_nike_quarters_trailing_year_and_their_metrics_reach_the_store(sqlite_context_nike):
    receipt = collect_company(sqlite_context_nike, subject="NKE", ticker="NKE")
    store = sqlite_context_nike.store("NKE")
    fiscal_2026 = store.rows("quarters", "NKE", line_item="revenue", period_type="Q", fiscal_year=2026)
    assert [row["fiscal_quarter"] for row in fiscal_2026] == [1, 2, 3, 4]
    assert sum(row["value"] for row in fiscal_2026) == pytest.approx(46_398e6)
    assert receipt.periods["quarterly"][-1] == "FY2027Q1"
    [trailing] = store.rows("quarters", "NKE", line_item="revenue", period_type="TTM")
    assert (trailing["fiscal_year"], trailing["fiscal_quarter"], trailing["detail"]) == (
        2027, 1, "sum of four quarters")
    [interim] = store.rows("metrics", "NKE", metric="net_debt", period_type="Q", fiscal_year=2026, fiscal_quarter=4)
    assert interim["value"] == -1_085e6
    [trailing_margin] = store.rows("metrics", "NKE", metric="gross_margin_pct", period_type="TTM")
    assert trailing_margin["value"] is not None


def test_nike_shares_outstanding_is_unmapped_and_the_collection_has_gaps(context_nike):
    receipt = collect_company(context_nike, subject="NKE", ticker="NKE")
    assert receipt.status == "complete_with_gaps"
    assert status(receipt, "shares_outstanding") == "unmapped"
    assert status(receipt, "total_liabilities") == "unmapped"
    assert receipt.periods["annual"] == [2026] and receipt.periods["latest_period_end"] == "2026-08-31"


def test_a_catch_all_line_item_gets_no_value_in_a_year_whose_coverage_fails(sqlite_context_nike):
    receipt = collect_company(sqlite_context_nike, subject="NKE", ticker="NKE")
    rows = sqlite_context_nike.store("NKE")
    assert check(receipt, "balance_sheet_coverage", 2026).status == "fail"
    assert rows.rows("balance_sheet", "NKE", line_item="other_equity") == []
    assert "other_equity" not in [line.name for line in receipt.line_items]


def test_the_receipt_names_only_the_latest_eight_quarters(context_nike):
    receipt = collect_company(context_nike, subject="NKE", ticker="NKE")
    quarterly, latest = receipt.periods["quarterly"], receipt.periods["latest_quarters"]
    assert len(quarterly) > 8
    assert len(latest) == 8
    assert latest == quarterly[-8:]
