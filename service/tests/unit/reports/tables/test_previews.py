from datetime import date

import pytest

from solidus.kernel.facade import FiledRow, TABLE_NAMES
from solidus.kernel.records import Period
from solidus.reports.tables.company import (
    BALANCE_SHEET_ROWS,
    CASH_FLOW_ROWS,
    CASH_SPENT_ROWS,
    INCOME_STATEMENT_ROWS,
    METRIC_PREFIX,
    QUARTER_ROWS,
    QUARTERLY_ROWS,
    RETURNS_ROWS,
)
from solidus.reports.tables.model import BuiltTable, Cell, RowFigure, table_data
from solidus.reports.tables.presented import statement_as_presented
from solidus.reports.tables.previews import PREVIEW_LINES, preview_rows

FISCAL_2026 = Period(date(2025, 6, 1), date(2026, 5, 31))
OWN_TABLES = {
    "income_statement": INCOME_STATEMENT_ROWS, "balance_sheet": BALANCE_SHEET_ROWS, "cash_flow": CASH_FLOW_ROWS,
    "quarterly_results": QUARTERLY_ROWS, "quarter_results": QUARTER_ROWS, "returns": RETURNS_ROWS,
    "cash_spent": CASH_SPENT_ROWS,
}


def previewed(table: str, *concepts: str) -> list[str]:
    return [concepts[place] for place in preview_rows(table, [f"us-gaap:{concept}" for concept in concepts])]


def test_a_preview_names_the_places_of_its_rows_in_the_specifications_order():
    names = ["cfo", "capex", "acquisitions", "dividends_paid", "buybacks", "fcf"]

    assert [names[place] for place in preview_rows("cash_flow", names)] == [
        "cfo", "capex", "fcf", "buybacks", "dividends_paid"]


def test_a_row_the_table_leaves_out_is_skipped():
    assert preview_rows("income_statement", ["revenue", "operating_income", "net_income", "eps"]) == [0, 1, 2, 3]


@pytest.mark.parametrize("rows, previewed_rows", [(3, [0, 1, 2]), (20, list(range(8)))])
def test_a_table_with_no_line_named_previews_its_first_eight_rows(rows, previewed_rows):
    assert preview_rows("peer_growth", [None] * rows) == previewed_rows
    assert preview_rows("cash_flow_as_presented", ["acme:Own"] * rows) == previewed_rows


def test_every_preview_is_of_a_table_and_every_line_of_an_own_table_is_one_of_its_rows():
    assert set(PREVIEW_LINES) <= set(TABLE_NAMES)
    for table, rows in OWN_TABLES.items():
        assert {name for line in PREVIEW_LINES[table] for name in line} <= {
            row.removeprefix(METRIC_PREFIX) for row in rows}, table


def test_each_income_statement_shows_the_subtotals_it_files():
    pretax = "IncomeLossFromContinuingOperationsBeforeIncomeTaxes"
    nike = ("RevenueFromContractWithCustomerExcludingAssessedTax", "GrossProfit",
            "SellingGeneralAndAdministrativeExpense", f"{pretax}ExtraordinaryItemsNoncontrollingInterest",
            "NetIncomeLoss", "EarningsPerShareDiluted")
    coca_cola = ("Revenues", "GrossProfit", "SellingGeneralAndAdministrativeExpense", "OperatingIncomeLoss",
                 f"{pretax}ExtraordinaryItemsNoncontrollingInterest", "NetIncomeLoss", "EarningsPerShareDiluted")
    under_armour = (*coca_cola[:4], f"{pretax}MinorityInterestAndIncomeLossFromEquityMethodInvestments",
                    *coca_cola[5:])

    assert previewed("income_statement_as_presented", "MarketingAndAdvertisingExpense", *nike) == list(nike)
    assert previewed("income_statement_as_presented", "ProfitLoss", *coca_cola) == list(coca_cola)
    assert previewed("income_statement_as_presented", *under_armour) == list(under_armour)


def test_each_balance_sheet_shows_the_subtotals_it_files():
    nike = ("CashAndCashEquivalentsAtCarryingValue", "AssetsCurrent", "Assets", "LiabilitiesCurrent",
            "LongTermDebtNoncurrent", "StockholdersEquity", "LiabilitiesAndStockholdersEquity")
    coca_cola = (*nike[:4], "LongTermDebtAndCapitalLeaseObligations", *nike[5:])
    under_armour = (*nike[:5], "Liabilities", *nike[5:])

    assert previewed("balance_sheet_as_presented", "Goodwill", *nike) == list(nike)
    assert previewed("balance_sheet_as_presented", *coca_cola, "MinorityInterest") == list(coca_cola)
    assert previewed("balance_sheet_as_presented", *under_armour) == list(under_armour)


def test_each_cash_flow_shows_the_subtotals_it_files():
    cash = "CashCashEquivalentsRestrictedCashAndRestrictedCashEquivalents"
    nike = ("NetIncomeLoss", "NetCashProvidedByUsedInOperatingActivities", "NetCashProvidedByUsedInInvestingActivities",
            "NetCashProvidedByUsedInFinancingActivities", f"EffectOfExchangeRateOn{cash}",
            f"{cash}PeriodIncreaseDecreaseIncludingExchangeRateEffect")
    coca_cola = ("ProfitLoss", *nike[1:])

    assert previewed("cash_flow_as_presented", *nike, "ShareBasedCompensation") == list(nike)
    assert previewed("cash_flow_as_presented", *coca_cola) == list(coca_cola)


def test_the_data_of_a_table_carries_its_preview():
    rows = tuple((Cell(name),) for name in ("Capital expenditures", "Cash flow from operations"))
    table = BuiltTable("cash_flow", "Cash flow", ("",), rows,
                       row_figures=(RowFigure("line_item", "capex"), RowFigure("line_item", "cfo")))

    assert table_data(table)["preview_rows"] == [1, 0]


def test_a_statement_as_presented_is_previewed_by_its_concepts_and_not_by_its_labels():
    filed = [FiledRow("income", position, 1, concept, label, False, FISCAL_2026, 1e6, unit="USD")
             for position, concept, label in ((1, "us-gaap:CostOfRevenue", "Revenue, cost of"),
                                              (2, "us-gaap:Revenues", "Turnover"))]

    answer = table_data(statement_as_presented("income", filed, "Mini Corp"))

    assert [answer["rows"][place]["cells"][0]["text"] for place in answer["preview_rows"]] == ["Turnover"]
