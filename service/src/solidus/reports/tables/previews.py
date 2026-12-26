"""The rows a table shows at Trend, in order. A line is named by its figure in the service's own tables and by XBRL
concepts, the first one filed winning, in the statements as presented."""
from collections.abc import Mapping, Sequence

FIRST_ROWS = 8

Line = tuple[str, ...]


def _figures(*names: str) -> tuple[Line, ...]:
    return tuple((name,) for name in names)


def _concepts(*names: str) -> Line:
    return tuple(f"us-gaap:{name}" for name in names)


PREVIEW_LINES: Mapping[str, tuple[Line, ...]] = {
    "income_statement": _figures("revenue", "gross_profit", "operating_income", "net_income", "eps"),
    "balance_sheet": _figures("cash", "total_current_assets", "total_debt", "total_liabilities", "book_equity"),
    "cash_flow": _figures("cfo", "capex", "fcf", "buybacks", "dividends_paid"),
    "quarterly_results": _figures("revenue", "gross_margin_pct", "operating_margin_pct", "net_income", "eps", "fcf"),
    "quarter_results": _figures("revenue", "gross_margin_pct", "operating_income", "net_income", "eps", "cfo", "fcf"),
    "returns": _figures("roic_pct", "roe_pct", "ebitda", "net_debt_to_ebitda", "ebitda_to_interest",
                        "fcf_conversion_pct"),
    "cash_spent": _figures("fcf", "buybacks", "dividends_paid", "debt_repaid", "debt_issued"),
    "income_statement_as_presented": (
        _concepts("Revenues", "RevenueFromContractWithCustomerExcludingAssessedTax",
                  "RevenueFromContractWithCustomerIncludingAssessedTax", "SalesRevenueNet"),
        _concepts("GrossProfit"),
        _concepts("SellingGeneralAndAdministrativeExpense", "OperatingExpenses", "CostsAndExpenses"),
        _concepts("OperatingIncomeLoss"),
        _concepts("IncomeLossFromContinuingOperationsBeforeIncomeTaxesExtraordinaryItemsNoncontrollingInterest",
                  "IncomeLossFromContinuingOperationsBeforeIncomeTaxesMinorityInterestAndIncomeLossFromEquityMethod"
                  "Investments"),
        _concepts("NetIncomeLoss", "ProfitLoss", "NetIncomeLossAvailableToCommonStockholdersBasic"),
        _concepts("EarningsPerShareDiluted", "EarningsPerShareBasicAndDiluted"),
    ),
    "balance_sheet_as_presented": (
        _concepts("CashAndCashEquivalentsAtCarryingValue",
                  "CashCashEquivalentsRestrictedCashAndRestrictedCashEquivalents",
                  "CashCashEquivalentsAndShortTermInvestments"),
        _concepts("AssetsCurrent"),
        _concepts("Assets"),
        _concepts("LiabilitiesCurrent"),
        _concepts("LongTermDebtNoncurrent", "LongTermDebtAndCapitalLeaseObligations", "LongTermDebt"),
        _concepts("Liabilities"),
        _concepts("StockholdersEquity", "StockholdersEquityIncludingPortionAttributableToNoncontrollingInterest"),
        _concepts("LiabilitiesAndStockholdersEquity"),
    ),
    "cash_flow_as_presented": (
        _concepts("NetIncomeLoss", "ProfitLoss"),
        _concepts("NetCashProvidedByUsedInOperatingActivities",
                  "NetCashProvidedByUsedInOperatingActivitiesContinuingOperations"),
        _concepts("NetCashProvidedByUsedInInvestingActivities",
                  "NetCashProvidedByUsedInInvestingActivitiesContinuingOperations"),
        _concepts("NetCashProvidedByUsedInFinancingActivities",
                  "NetCashProvidedByUsedInFinancingActivitiesContinuingOperations"),
        _concepts("EffectOfExchangeRateOnCashCashEquivalentsRestrictedCashAndRestrictedCashEquivalents",
                  "EffectOfExchangeRateOnCashCashEquivalentsRestrictedCashAndRestrictedCashEquivalentsIncluding"
                  "DisposalGroupAndDiscontinuedOperations",
                  "EffectOfExchangeRateOnCashAndCashEquivalents"),
        _concepts("CashCashEquivalentsRestrictedCashAndRestrictedCashEquivalentsPeriodIncreaseDecreaseIncluding"
                  "ExchangeRateEffect",
                  "CashCashEquivalentsRestrictedCashAndRestrictedCashEquivalentsPeriodIncreaseDecreaseExcluding"
                  "ExchangeRateEffect",
                  "CashAndCashEquivalentsPeriodIncreaseDecrease"),
    ),
}


def preview_rows(table: str, row_names: Sequence[str | None]) -> list[int]:
    """The places of the preview's rows. A line the table leaves out is skipped."""
    places = {name: place for place, name in reversed(list(enumerate(row_names)))}
    filed = [next((places[name] for name in line if name in places), None) for line in PREVIEW_LINES.get(table, ())]
    return [place for place in filed if place is not None] or list(range(min(len(row_names), FIRST_ROWS)))
