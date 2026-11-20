from collections.abc import Mapping, Sequence
from dataclasses import replace
from datetime import date

from research_data.aggregate.annual import AnnualFacts
from research_data.aggregate.checks import COVERAGE, covering_line_items, valued_balance_leaves
from research_data.aggregate.claims import ANNUAL, NOT_REPORTED
from research_data.aggregate.filed_statements import FiledStatements
from research_data.aggregate.quarterly import QUARTERLY_FORMS
from research_data.domain.expressions import concepts
from research_data.domain.line_items import REGISTRY
from research_data.domain.records import CheckResult, Fact, LineItemMapping, LineItemValue, NotReportedDeclaration

UNMAPPED = "unmapped"
PASS = "pass"
QUARTER = "Q"
TRAILING = "TTM"
DECLARABLE_STATEMENTS = ("income", "cash_flow")

QuarterEnd = tuple[int, int, date]


def _on_balance_side(line_item: str) -> bool:
    return REGISTRY[line_item].balance_side is not None


def mark_balance_sheet_absences(
    values: Sequence[LineItemValue], checks: Sequence[CheckResult]
) -> list[LineItemValue]:
    covered_years = {check.fiscal_year for check in checks if check.name == COVERAGE and check.status == PASS}
    return [
        replace(value, status=NOT_REPORTED, value=None, expression=None, detail=(
            f"no line on the fiscal {value.fiscal_year} balance sheet: "
            "every line with an amount is assigned to another line item"))
        if value.period_type == ANNUAL and value.status == UNMAPPED and _on_balance_side(value.line_item)
        and value.fiscal_year in covered_years else value
        for value in values
    ]


def _known_tags(line_item: str, mappings: Sequence[LineItemMapping]) -> list[str]:
    stored = (concept for m in mappings if m.line_item == line_item for concept in concepts(m.expression))
    return list(dict.fromkeys([*REGISTRY[line_item].defaults, *stored]))


def _tag_with_amount(tags: Sequence[str], facts: Sequence[Fact], end: date) -> str | None:
    with_amount = {
        fact.concept for fact in facts
        if fact.period.is_instant and fact.period.end == end and fact.form in QUARTERLY_FORMS and fact.value != 0
    }
    return next((tag for tag in tags if tag in with_amount), None)


def _unproven(
    end: date, reports: Sequence[FiledStatements], annual: Sequence[LineItemValue], fiscal_year: int
) -> str | None:
    report = next((report for report in reports if valued_balance_leaves(report, end)), None)
    if report is None:
        return f"no filed balance sheet for {end.isoformat()} to check"
    unassigned = next((leaf for leaf in valued_balance_leaves(report, end)
                       if not covering_line_items(annual, report, fiscal_year, leaf)), None)
    if unassigned is not None:
        return f"{unassigned} on the balance sheet of {end.isoformat()} is not assigned"
    return None


def _later_quarter_row(
    marked: LineItemValue, quarter: QuarterEnd, unproven: str | None, tag_with_amount: str | None
) -> LineItemValue:
    fiscal_year, fiscal_quarter, end = quarter
    if unproven is not None:
        status, detail = UNMAPPED, unproven
    elif tag_with_amount is not None:
        status = UNMAPPED
        detail = (f"{tag_with_amount} has an amount on {end.isoformat()}; "
                  f"the line appeared after fiscal {marked.fiscal_year}")
    else:
        status = NOT_REPORTED
        detail = (f"not reported on the fiscal {marked.fiscal_year} balance sheet; every line with an amount on the "
                  f"balance sheet of {end.isoformat()} is assigned to another line item, and none of its known tags "
                  "has an amount on that date")
    return LineItemValue(marked.line_item, QUARTER, fiscal_year, fiscal_quarter, end, None, status, None, detail)


def _declared(
    value: LineItemValue, filed: Mapping[int, FiledStatements], annual: AnnualFacts,
    mappings: Sequence[LineItemMapping],
) -> LineItemValue:
    fiscal_year, statement = value.fiscal_year, REGISTRY[value.line_item].statement
    statements = filed.get(fiscal_year)
    if statements is None or not statements.rows.get(statement):
        return replace(value, detail=(
            f"declared not reported, but fiscal {fiscal_year} has no filed {statement} statement to check"))
    end = annual.period_end(fiscal_year)
    tag = next((tag for tag in _known_tags(value.line_item, mappings)
                if statements.value(statement, tag, end) not in (None, 0)), None)
    if tag is not None:
        return replace(value, detail=(
            f"declared not reported, but the filed {statement} statement has a row tagged {tag}"))
    return replace(value, status=NOT_REPORTED, value=None, expression=None, detail=(
        f"declared not reported; no row of the fiscal {fiscal_year} {statement} statement carries one of its "
        "known tags"))


def apply_declarations(
    values: Sequence[LineItemValue],
    declarations: Sequence[NotReportedDeclaration],
    filed: Mapping[int, FiledStatements],
    annual: AnnualFacts,
    mappings: Sequence[LineItemMapping],
) -> list[LineItemValue]:
    return [
        _declared(value, filed, annual, mappings)
        if value.period_type == ANNUAL and value.status == UNMAPPED
        and REGISTRY[value.line_item].statement in DECLARABLE_STATEMENTS
        and any(d.line_item == value.line_item and d.covers(value.fiscal_year) for d in declarations)
        else value
        for value in values
    ]


def quarterly_absences(
    annual_values: Sequence[LineItemValue],
    quarter_values: Sequence[LineItemValue],
    *,
    facts: Sequence[Fact],
    mappings: Sequence[LineItemMapping],
    quarterly_reports: Sequence[FiledStatements],
) -> list[LineItemValue]:
    annual = [value for value in annual_values if value.period_type == ANNUAL]
    quarters = sorted(
        {(v.fiscal_year, v.fiscal_quarter, v.period_end) for v in quarter_values if v.period_type == QUARTER},
        key=lambda quarter: quarter[2],
    )
    marked = {
        (value.line_item, value.fiscal_year): value for value in annual
        if value.status == NOT_REPORTED and _on_balance_side(value.line_item)
    }
    if not marked or not quarters:
        return []
    year_ends = {value.fiscal_year: value.period_end for value in annual}
    latest_year = max(year_ends)
    later_quarters = [quarter for quarter in quarters if quarter[2] > year_ends[latest_year]]
    unproven = {quarter: _unproven(quarter[2], quarterly_reports, annual, latest_year) for quarter in later_quarters}

    rows: list[LineItemValue] = []
    for line_item in sorted({line_item for line_item, _ in marked}):
        tags = _known_tags(line_item, mappings)
        latest_mark = marked.get((line_item, latest_year))
        item_rows = []
        for quarter in quarters:
            fiscal_year, fiscal_quarter, end = quarter
            own_year_mark = marked.get((line_item, fiscal_year))
            if own_year_mark is not None and own_year_mark.period_end == end:
                item_rows.append(replace(own_year_mark, period_type=QUARTER, fiscal_quarter=fiscal_quarter))
            elif latest_mark is not None and quarter in unproven:
                item_rows.append(_later_quarter_row(
                    latest_mark, quarter, unproven[quarter], _tag_with_amount(tags, facts, end)))
        rows.extend(item_rows)
        if item_rows and item_rows[-1].period_end == quarters[-1][2]:
            rows.append(replace(item_rows[-1], period_type=TRAILING))
    return rows


def _label(value: LineItemValue) -> tuple[str, str, int, int | None]:
    return value.line_item, value.period_type, value.fiscal_year, value.fiscal_quarter


def with_absences(values: Sequence[LineItemValue], absences: Sequence[LineItemValue]) -> list[LineItemValue]:
    absence_by_label = {_label(absence): absence for absence in absences}
    merged = []
    for value in values:
        absence = absence_by_label.pop(_label(value), None)
        merged.append(value if absence is None or value.value is not None else absence)
    return [*merged, *absence_by_label.values()]
