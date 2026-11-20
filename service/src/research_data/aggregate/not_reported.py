from collections.abc import Sequence
from dataclasses import replace
from datetime import date

from research_data.aggregate.checks import COVERAGE
from research_data.aggregate.claims import ANNUAL, NOT_REPORTED
from research_data.aggregate.quarterly import QUARTERLY_FORMS
from research_data.domain.expressions import concepts
from research_data.domain.line_items import REGISTRY
from research_data.domain.records import CheckResult, Fact, LineItemMapping, LineItemValue

UNMAPPED = "unmapped"
PASS = "pass"
QUARTER = "Q"
TRAILING = "TTM"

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


def _quarter_row(
    line_item: str, quarter: QuarterEnd, latest_year: int, tags: Sequence[str], facts: Sequence[Fact]
) -> LineItemValue:
    fiscal_year, fiscal_quarter, end = quarter
    tag = _tag_with_amount(tags, facts, end)
    if tag is None:
        status = NOT_REPORTED
        detail = (f"not reported on the fiscal {latest_year} balance sheet, "
                  f"and none of its known tags has an amount on {end.isoformat()}")
    else:
        status = UNMAPPED
        detail = f"{tag} has an amount on {end.isoformat()}; the line appeared after fiscal {latest_year}"
    return LineItemValue(line_item, QUARTER, fiscal_year, fiscal_quarter, end, None, status, None, detail)


def quarterly_absences(
    annual_values: Sequence[LineItemValue],
    quarter_values: Sequence[LineItemValue],
    facts: Sequence[Fact],
    mappings: Sequence[LineItemMapping],
) -> list[LineItemValue]:
    annual = [value for value in annual_values if value.period_type == ANNUAL]
    quarters = sorted(
        {(v.fiscal_year, v.fiscal_quarter, v.period_end) for v in quarter_values if v.period_type == QUARTER},
        key=lambda quarter: quarter[2],
    )
    if not annual or not quarters:
        return []
    latest_year = max(value.fiscal_year for value in annual)
    absent = sorted({
        value.line_item for value in annual
        if value.fiscal_year == latest_year and value.status == NOT_REPORTED and _on_balance_side(value.line_item)
    })
    rows: list[LineItemValue] = []
    for line_item in absent:
        tags = _known_tags(line_item, mappings)
        item_rows = [_quarter_row(line_item, quarter, latest_year, tags, facts) for quarter in quarters]
        rows.extend([*item_rows, replace(item_rows[-1], period_type=TRAILING)])
    return rows
