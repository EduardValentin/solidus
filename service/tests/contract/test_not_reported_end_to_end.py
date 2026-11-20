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


def _unassigned_balance_lines(context: ServiceContext) -> tuple[list[str], list[str]]:
    rows = read_statement_as_filed(context, subject=TICKER, ticker=TICKER, statement="balance",
                                   fiscal_year=FISCAL_YEAR)
    total_assets = next(row["position"] for row in rows if row["concept"] == "us-gaap:Assets")
    unassigned = [row for row in rows if row["assigned_to"] is None and not row["is_total"] and row["value"]]
    assets = [row["concept"] for row in unassigned if row["position"] < total_assets]
    liabilities = [row["concept"] for row in unassigned if row["position"] > total_assets]
    return list(dict.fromkeys(assets)), list(dict.fromkeys(liabilities))


def _propose(context: ServiceContext, line_item: str, tags: list[str]) -> None:
    result = propose_mapping(context, subject=TICKER, ticker=TICKER, line_item=line_item,
                             expression=" + ".join(tags), fiscal_year_from=FISCAL_YEAR, fiscal_year_to=FISCAL_YEAR)
    assert result.accepted, (line_item, result.reasons)


@pytest.fixture(scope="module")
def fully_assigned(live_context, tmp_path_factory) -> ServiceContext:
    context = replace(live_context, workspace=tmp_path_factory.mktemp("not-reported"), years=TEN_YEARS)
    receipt = collect_company(context, subject=TICKER, ticker=TICKER)
    assert receipt.status != "failed", receipt.reason
    assets, liabilities = _unassigned_balance_lines(context)
    assert INTANGIBLES_TAG in assets and "lulu:UnredeemedGiftCardLiability" in liabilities
    _propose(context, "intangibles", [INTANGIBLES_TAG])
    _propose(context, "other_assets", [tag for tag in assets if tag != INTANGIBLES_TAG])
    _propose(context, "other_liabilities", liabilities)
    return context


def test_the_balance_sheet_is_fully_assigned(fully_assigned):
    [coverage] = read_data(fully_assigned, subject=TICKER, table="checks", ticker=TICKER,
                           filters={"name": "balance_sheet_coverage", "fiscal_year": FISCAL_YEAR})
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
