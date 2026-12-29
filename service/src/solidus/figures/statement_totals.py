import re
from collections.abc import Sequence
from dataclasses import replace

from solidus.figures.annual_values import AnnualValues
from solidus.figures.filed_statements import FiledStatements
from solidus.kernel.facade import is_annual, LineItemValue, REGISTRY

LIABILITY_PARTS = {
    "us-gaap:LiabilitiesCurrent", "us-gaap:LiabilitiesNoncurrent", "us-gaap:OperatingLeaseLiabilityNoncurrent",
    "us-gaap:DeferredIncomeTaxLiabilitiesNet", "us-gaap:OtherLiabilitiesNoncurrent",
    "us-gaap:LongTermDebtNoncurrent", "us-gaap:LongTermDebtAndFinanceLeaseObligationsNoncurrent",
    "us-gaap:ContractWithCustomerLiabilityNoncurrent", "us-gaap:FinanceLeaseLiabilityNoncurrent",
}


FORMULAS = {
    "gross_profit": ("revenue", "-", "cost_of_revenue"),
    "selling_general_admin": ("sales_marketing", "+", "general_admin"),
    "total_liabilities": ("total_liabilities_and_equity", "-", "book_equity"),
}


def _liabilities(year: dict[str, LineItemValue], filed: FiledStatements) -> bool:
    total, equity = year["total_liabilities_and_equity"], year["book_equity"]
    if total.value != year["total_assets"].value or total.expression != "us-gaap:LiabilitiesAndStockholdersEquity":
        return False
    if equity.expression not in REGISTRY["book_equity"].defaults:
        return False
    parts = {child for child, parent in filed.parents.get("balance", {}).items()
             if parent == total.expression}
    if filed.value("balance", "us-gaap:CommitmentsAndContingencies", total.period_end) in (None, 0):
        parts.discard("us-gaap:CommitmentsAndContingencies")
    if equity.expression not in parts or not parts - {equity.expression} <= LIABILITY_PARTS:
        return False
    amounts = [filed.value("balance", part, total.period_end) for part in parts]
    return len(parts) > 1 and None not in amounts and sum(amounts) == total.value


def _debt_note(value: LineItemValue, year: dict[str, LineItemValue], annual: AnnualValues) -> LineItemValue:
    if (value.status != "mismatch" or value.expression != "us-gaap:LongTermDebtCurrent"
            or value.expression in annual.filed[value.fiscal_year].concepts("balance")):
        return value
    noncurrent = year["long_term_debt"]
    if (noncurrent.expression != "us-gaap:LongTermDebtNoncurrent"
            or not _confirmed(noncurrent, annual.filed[value.fiscal_year])):
        return value
    current = annual.values(value.expression).get(value.fiscal_year)
    total = annual.values("us-gaap:LongTermDebt").get(value.fiscal_year)
    if current is None or current <= 0 or current + noncurrent.value != total:
        return value
    if not annual.annual.confirms_instants(value.fiscal_year, {
        value.expression: current, noncurrent.expression: noncurrent.value, "us-gaap:LongTermDebt": total,
    }):
        return value
    return replace(value, status="resolved", value=current,
                   detail="debt note reconciles current and noncurrent debt to us-gaap:LongTermDebt")


def _confirmed(value: LineItemValue, filed: FiledStatements) -> bool:
    item = REGISTRY[value.line_item]
    rows = [r for r in filed.rows.get(item.statement, []) if r.concept == value.expression
            and r.period.end == value.period_end and r.unit == item.unit
            and (r.period.is_instant if item.statement == "balance" else is_annual(r.period))]
    return value.value is not None and {row.value for row in rows} == {value.value}


def _other_costs(cost: LineItemValue, filed: FiledStatements) -> bool:
    for row in filed.rows.get("income", []):
        if row.period.end != cost.period_end or row.concept == cost.expression or not row.value:
            continue
        if row.concept in REGISTRY["cost_of_revenue"].defaults or re.search(
                r"costs? of (?:goods|sales|revenues?|services?|products?)", row.label, re.I):
            return True
    return False


def _combined_expenses(value: LineItemValue, year: dict[str, LineItemValue], filed: FiledStatements) -> LineItemValue:
    combined = year["selling_general_admin"]
    if combined.expression != "us-gaap:SellingGeneralAndAdministrativeExpense" or combined.value is None:
        return value
    if any(year[item].expression for item in ("sales_marketing", "general_admin")):
        return value
    rows = [r for r in filed.rows.get("income", []) if r.period.end == value.period_end]
    if not _confirmed(combined, filed):
        return value
    if any(r.concept != combined.expression and re.search(r"marketing|selling|administrative", r.label, re.I)
           for r in rows):
        return value
    return replace(value, status="not_reported", detail="reported together in selling_general_admin")


def supplement_statements(values: Sequence[LineItemValue], annual: AnnualValues) -> list[LineItemValue]:
    years = {y: {v.line_item: v for v in values if v.fiscal_year == y} for y in annual.annual.fiscal_years}

    def supplement(v: LineItemValue) -> LineItemValue:
        filed = annual.filed.get(v.fiscal_year)
        if not filed:
            return v
        year = years[v.fiscal_year]
        if v.line_item == "current_debt":
            return _debt_note(v, year, annual)
        if v.status != "unmapped" or v.expression:
            return v
        if v.line_item in ("sales_marketing", "general_admin"):
            return _combined_expenses(v, year, filed)
        if v.line_item not in FORMULAS:
            return v
        left, sign, right = FORMULAS[v.line_item]
        a, b = year[left], year[right]
        if a.value is None or b.value is None or a.expression == b.expression:
            return v
        if not _confirmed(a, filed) or not _confirmed(b, filed):
            return v
        if v.line_item == "gross_profit" and _other_costs(b, filed):
            return v
        if v.line_item == "total_liabilities" and not _liabilities(year, filed):
            return v
        if v.line_item == "selling_general_admin" and (
                a.expression != "us-gaap:SellingAndMarketingExpense" or
                b.expression != "us-gaap:GeneralAndAdministrativeExpense"):
            return v
        return replace(v, status="computed", value=a.value + b.value if sign == "+" else a.value - b.value,
                       expression=f"{a.expression} {sign} {b.expression}", detail=f"{left} {sign} {right}")

    return [supplement(value) for value in values]
