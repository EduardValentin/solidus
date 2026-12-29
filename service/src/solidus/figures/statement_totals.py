import re
from collections.abc import Callable, Sequence
from dataclasses import dataclass, replace

from solidus.figures.annual_values import AnnualValues
from solidus.figures.claims import has_filed_candidate
from solidus.figures.filed_statements import FiledStatements
from solidus.kernel.facade import is_annual, LineItemValue, REGISTRY

NON_DIVIDEND_FLOWS = {
    *REGISTRY["debt_issued"].defaults, *REGISTRY["debt_repaid"].defaults, *REGISTRY["buybacks"].defaults,
    "us-gaap:ProceedsFromShortTermDebt", "us-gaap:ProceedsFromStockOptionsExercised",
    "us-gaap:ProceedsFromIssuanceOfSharesUnderIncentiveAndShareBasedCompensationPlansIncludingStockOptions",
    "us-gaap:ProceedsFromSaleOfTreasuryStock", "us-gaap:PaymentsRelatedToTaxWithholdingForShareBasedCompensation",
    "us-gaap:PaymentForContingentConsiderationLiabilityFinancingActivities",
    "us-gaap:PaymentForFinanceLeasePrincipalPayment", "us-gaap:PaymentForExciseTaxOnRepurchaseOfCommonStock",
}


def _dividends(value: LineItemValue, filed: FiledStatements) -> LineItemValue:
    parent = REGISTRY[value.line_item].required_parent
    parts = filed.reconciled_children("cash_flow", parent, value.period_end)
    if not parts or any(row.value and tag not in NON_DIVIDEND_FLOWS for tag, row in parts.items()):
        return value
    if any(r.period.end == value.period_end and re.search(r"dividend|distribution", r.label + r.concept, re.I)
           for r in filed.rows["cash_flow"]):
        return value
    return replace(value, status="not_reported", detail="no dividend line among reconciled financing cash flows")


LIABILITY_PARTS = {
    "us-gaap:LiabilitiesCurrent", "us-gaap:LiabilitiesNoncurrent", "us-gaap:OperatingLeaseLiabilityNoncurrent",
    "us-gaap:DeferredIncomeTaxLiabilitiesNet", "us-gaap:OtherLiabilitiesNoncurrent",
    "us-gaap:LongTermDebtNoncurrent", "us-gaap:LongTermDebtAndFinanceLeaseObligationsNoncurrent",
    "us-gaap:ContractWithCustomerLiabilityNoncurrent", "us-gaap:FinanceLeaseLiabilityNoncurrent",
}


@dataclass(frozen=True)
class Formula:
    left: str
    sign: str
    right: str
    eligible: Callable[[dict[str, LineItemValue], FiledStatements], bool]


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


def _single_cost(year: dict[str, LineItemValue], filed: FiledStatements) -> bool:
    cost = year["cost_of_revenue"]
    for row in filed.rows.get("income", []):
        if row.period.end != cost.period_end or row.concept == cost.expression or not row.value:
            continue
        if row.concept in REGISTRY["cost_of_revenue"].defaults or re.search(
                r"costs? of (?:goods|sales|revenues?|services?|products?)", row.label, re.I):
            return False
    return True


def _separate_expenses(year: dict[str, LineItemValue], filed: FiledStatements) -> bool:
    return (year["sales_marketing"].expression == "us-gaap:SellingAndMarketingExpense"
            and year["general_admin"].expression == "us-gaap:GeneralAndAdministrativeExpense")


FORMULAS = {
    "gross_profit": Formula("revenue", "-", "cost_of_revenue", _single_cost),
    "selling_general_admin": Formula("sales_marketing", "+", "general_admin", _separate_expenses),
    "total_liabilities": Formula("total_liabilities_and_equity", "-", "book_equity", _liabilities),
}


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
        if v.line_item == "dividends_paid":
            return _dividends(v, filed)
        if v.line_item in ("sales_marketing", "general_admin"):
            return _combined_expenses(v, year, filed)
        rule = FORMULAS.get(v.line_item)
        if not rule:
            return v
        if has_filed_candidate(v, filed):
            return replace(v, detail="a filed total needs review before computing this line")
        a, b = year[rule.left], year[rule.right]
        if a.expression == b.expression or not _confirmed(a, filed) or not _confirmed(b, filed):
            return v
        if not rule.eligible(year, filed):
            return v
        amount = a.value + b.value if rule.sign == "+" else a.value - b.value
        return replace(v, status="computed", value=amount, expression=f"{a.expression} {rule.sign} {b.expression}",
                       detail=f"{rule.left} {rule.sign} {rule.right}")

    return [supplement(value) for value in values]
