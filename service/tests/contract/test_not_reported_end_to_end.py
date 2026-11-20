from collections import Counter
from dataclasses import replace

import pytest

from research_data.usecases.collect_company import collect_company
from research_data.usecases.context import ServiceContext
from research_data.usecases.mappings import propose_mapping
from research_data.usecases.read import read_data, read_statement_as_filed

TICKER = "LULU"
FISCAL_YEAR = 2025
TEN_YEARS = 10
INTANGIBLES_TAG = "us-gaap:FiniteLivedIntangibleAssetsNet"
COUNTED_AS_ZERO = ("current_debt", "long_term_debt", "short_term_investments")

pytestmark = pytest.mark.live


def _unassigned_balance_lines(context: ServiceContext, fiscal_year: int) -> tuple[list[str], list[str]]:
    rows = read_statement_as_filed(context, subject=TICKER, ticker=TICKER, statement="balance",
                                   fiscal_year=fiscal_year)
    total_assets = next(row["position"] for row in rows if row["concept"] == "us-gaap:Assets")
    unassigned = [row for row in rows if row["assigned_to"] is None and not row["is_total"] and row["value"]]
    assets = [row["concept"] for row in unassigned if row["position"] < total_assets]
    liabilities = [row["concept"] for row in unassigned if row["position"] > total_assets]
    return list(dict.fromkeys(assets)), list(dict.fromkeys(liabilities))


def _propose(context: ServiceContext, line_item: str, tags: list[str], fiscal_year: int = FISCAL_YEAR) -> None:
    result = propose_mapping(context, subject=TICKER, ticker=TICKER, line_item=line_item,
                             expression=" + ".join(tags), fiscal_year_from=fiscal_year, fiscal_year_to=fiscal_year)
    assert result.accepted, (line_item, fiscal_year, result.reasons)


def _coverage(context: ServiceContext, fiscal_year: int) -> dict:
    [coverage] = read_data(context, subject=TICKER, table="checks", ticker=TICKER,
                           filters={"name": "balance_sheet_coverage", "fiscal_year": fiscal_year})
    return coverage


@pytest.fixture(scope="module")
def fully_assigned(live_context, tmp_path_factory) -> ServiceContext:
    context = replace(live_context, workspace=tmp_path_factory.mktemp("not-reported"), years=TEN_YEARS)
    receipt = collect_company(context, subject=TICKER, ticker=TICKER)
    assert receipt.status != "failed", receipt.reason
    assets, liabilities = _unassigned_balance_lines(context, FISCAL_YEAR)
    assert INTANGIBLES_TAG in assets and "lulu:UnredeemedGiftCardLiability" in liabilities
    _propose(context, "intangibles", [INTANGIBLES_TAG])
    _propose(context, "other_assets", [tag for tag in assets if tag != INTANGIBLES_TAG])
    _propose(context, "other_liabilities", liabilities)
    return context


def test_the_balance_sheet_is_fully_assigned(fully_assigned):
    coverage = _coverage(fully_assigned, FISCAL_YEAR)
    assert coverage["status"] == "pass", coverage["detail"]


def test_absent_debt_and_investments_are_not_reported(fully_assigned):
    rows = read_data(fully_assigned, subject=TICKER, table="balance_sheet", ticker=TICKER,
                     filters={"fiscal_year": FISCAL_YEAR})
    statuses = {row["line_item"]: row["status"] for row in rows if row["line_item"] in COUNTED_AS_ZERO}
    assert statuses == dict.fromkeys(COUNTED_AS_ZERO, "not_reported")


def test_net_debt_counts_the_absent_lines_as_zero_and_names_them(fully_assigned):
    [net_debt] = read_data(fully_assigned, subject=TICKER, table="metrics", ticker=TICKER,
                           filters={"metric": "net_debt", "period_type": "FY", "fiscal_year": FISCAL_YEAR})
    assert net_debt["value"] is not None
    assert set(net_debt["inputs_not_reported"].split(",")) == set(COUNTED_AS_ZERO)


def test_assigning_the_year_before_too_is_accepted_and_the_company_still_collects(fully_assigned):
    year_before = FISCAL_YEAR - 1
    assets, liabilities = _unassigned_balance_lines(fully_assigned, year_before)
    assert INTANGIBLES_TAG in assets and liabilities
    _propose(fully_assigned, "other_assets", assets, year_before)
    _propose(fully_assigned, "other_liabilities", liabilities, year_before)
    coverage = _coverage(fully_assigned, year_before)
    assert coverage["status"] == "pass", coverage["detail"]

    receipt = collect_company(fully_assigned, subject=TICKER, ticker=TICKER)
    assert receipt.status != "failed", receipt.reason
    quarters = read_data(fully_assigned, subject=TICKER, table="quarters", ticker=TICKER)
    labels = Counter((row["line_item"], row["period_type"], row["fiscal_year"], row["fiscal_quarter"])
                     for row in quarters)
    assert max(labels.values()) == 1
    intangibles = {(row["fiscal_year"], row["fiscal_quarter"]): row["status"] for row in quarters
                   if row["line_item"] == "intangibles" and row["period_type"] == "Q"}
    assert "resolved" in intangibles.values()
