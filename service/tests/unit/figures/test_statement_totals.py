from datetime import date

import pytest

from solidus.figures.annual import AnnualFacts
from solidus.figures.annual_values import AnnualValues
from solidus.figures.filed_statements import FiledStatements
from solidus.figures.mapping import resolve
from solidus.figures.statement_totals import supplement_statements
from solidus.kernel.records import Fact, FiledRow, Period

END = date(2025, 12, 31)
YEAR = Period(date(2025, 1, 1), END)
INSTANT = Period(None, END)


def figures(income, balance=(), notes=(), parts=()):
    rows = {}
    facts = []
    for statement, entries, period in (("income", income, YEAR), ("balance", balance, INSTANT), ("notes", notes, INSTANT)):
        rows[statement] = []
        for pos, (tag, amount) in enumerate(entries):
            concept = f"us-gaap:{tag}"
            facts.append(Fact(concept, "USD", period, amount, "report", "10-K", date(2026, 2, 1)))
            rows[statement].append(FiledRow(statement, pos, 1, concept, tag, False, period, amount, unit="USD"))
    parents = {f"us-gaap:{tag}": "us-gaap:LiabilitiesAndStockholdersEquity" for tag in parts}
    report = FiledStatements(rows, {}, True, {"balance": parents})
    annual = AnnualValues(AnnualFacts(facts, years=1), {2025: report})
    values = resolve(annual_values=annual, stored=[])
    return {v.line_item: v for v in supplement_statements(values, annual)}


def test_missing_subtotals_are_calculated_from_filed_components():
    rows = figures([("Revenues", 90), ("CostOfRevenue", 40), ("SellingAndMarketingExpense", 6),
                    ("GeneralAndAdministrativeExpense", 4)])

    assert (rows["gross_profit"].status, rows["gross_profit"].value) == ("computed", 50)
    assert rows["gross_profit"].expression == "us-gaap:Revenues - us-gaap:CostOfRevenue"
    assert rows["selling_general_admin"].value == 10


def test_separate_costs_of_goods_and_services_do_not_yield_a_partial_gross_profit():
    rows = figures([("Revenues", 90), ("CostOfGoodsSold", 40), ("CostOfServices", 20)])

    assert rows["gross_profit"].status == "unmapped"


def test_a_reported_total_is_never_replaced_and_a_combined_expense_is_not_split():
    rows = figures([("Revenues", 90), ("CostOfRevenue", 40), ("GrossProfit", 49),
                    ("SellingGeneralAndAdministrativeExpense", 10)])

    assert rows["gross_profit"].value == 49
    assert rows["general_admin"].status == rows["sales_marketing"].status == "not_reported"
    assert rows["general_admin"].value is None


@pytest.mark.parametrize("other, expected", [("OtherLiabilitiesNoncurrent", 60), ("TemporaryEquity", None)])
def test_liabilities_require_an_independent_sum_without_unclassified_equity(other, expected):
    balance = [("Assets", 100), ("LiabilitiesAndStockholdersEquity", 100), ("StockholdersEquity", 40),
               ("LiabilitiesCurrent", 35), (other, 25)]

    rows = figures([("Revenues", 100)], balance, parts=["StockholdersEquity", "LiabilitiesCurrent", other])

    assert rows["total_liabilities"].value == expected


@pytest.mark.parametrize("total, expected", [(55, 5), (56, None)])
def test_the_debt_note_requires_agreement_with_noncurrent_and_total_debt(total, expected):
    rows = figures([("Revenues", 100)], [("LongTermDebtNoncurrent", 50)],
                   [("LongTermDebtCurrent", 5), ("LongTermDebt", total)])

    assert rows["current_debt"].value == expected
