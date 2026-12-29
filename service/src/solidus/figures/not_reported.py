import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field, replace
from datetime import date

from solidus.figures.annual import AnnualFacts
from solidus.figures.checks import BALANCE, COVERAGE, covering_line_items, valued_balance_leaves
from solidus.figures.claims import ANNUAL, has_filed_candidate, NOT_REPORTED
from solidus.figures.filed_statements import FiledStatements
from solidus.figures.note_sources import note_candidates
from solidus.figures.quarterly import QUARTERLY_FORMS
from solidus.kernel.facade import (
    CheckResult,
    concepts,
    DECLARABLE_STATEMENTS,
    Fact,
    FiledRow,
    LineItemMapping,
    LineItemValue,
    NotReportedDeclaration,
    REGISTRY,
)

UNMAPPED = "unmapped"
PASS = "pass"
QUARTER = "Q"
TRAILING = "TTM"
LIABILITY_BUCKET = "other_liabilities"
ASSET_BUCKET = "other_assets"
DEBT_LINE_ITEMS = ("long_term_debt", "current_debt")
SHORT_TERM_INVESTMENTS = "short_term_investments"
DEBT_WORDS = (
    "debt", "borrowing", "loan", "notes payable", "senior notes", "convertible notes", "credit facility",
    "credit facilities", "line of credit", "lines of credit", "commercial paper",
)
SHORT_TERM_INVESTMENT_WORDS = ("short term investments", "marketable securities")
LONG_TERM_WORDS = ("noncurrent", "non current", "long term")
_WORD_START_INSIDE_A_TAG = re.compile(r"(?<=[a-z0-9])(?=[A-Z])|(?<=[A-Z])(?=[A-Z][a-z])")
_NOT_A_LETTER_OR_DIGIT = re.compile(r"[^a-z0-9]+")

QuarterEnd = tuple[int, int, date]


def _on_balance_side(line_item: str) -> bool:
    return REGISTRY[line_item].balance_side is not None


def _words(row: FiledRow) -> str:
    tag_words = _WORD_START_INSIDE_A_TAG.sub(" ", row.concept.partition(":")[2])
    return _NOT_A_LETTER_OR_DIGIT.sub(" ", f"{row.label} {tag_words}".lower())


def _says(words: str, phrases: Sequence[str]) -> bool:
    return any(phrase in words for phrase in phrases)


def _swept_into_catch_alls(
    statements: FiledStatements, period_end: date, annual: Sequence[LineItemValue], fiscal_year: int
) -> dict[str, str]:
    lines = sorted(
        (row for row in statements.rows.get(BALANCE, ()) if row.period.end == period_end and row.value != 0),
        key=lambda row: row.position,
    )
    reasons: dict[str, str] = {}
    for line in lines:
        assigned_to = covering_line_items(annual, statements, fiscal_year, line.concept)
        words = _words(line)
        if LIABILITY_BUCKET in assigned_to and _says(words, DEBT_WORDS):
            for line_item in DEBT_LINE_ITEMS:
                reasons.setdefault(line_item, (
                    f'the line "{line.label}" is assigned to {LIABILITY_BUCKET} and reads as debt; '
                    "assign it to a debt line item"))
        if (ASSET_BUCKET in assigned_to and _says(words, SHORT_TERM_INVESTMENT_WORDS)
                and not _says(words, LONG_TERM_WORDS)):
            reasons.setdefault(SHORT_TERM_INVESTMENTS, (
                f'the line "{line.label}" is assigned to {ASSET_BUCKET} and reads as short-term investments; '
                f"assign it to {SHORT_TERM_INVESTMENTS}"))
    return reasons


def _no_line_detail(fiscal_year: int) -> str:
    return (f"no line on the fiscal {fiscal_year} balance sheet: "
            "every line with an amount is assigned to another line item")


def _not_reported_for_lack_of_a_line(value: LineItemValue) -> LineItemValue:
    return replace(value, status=NOT_REPORTED, value=None, expression=None, detail=_no_line_detail(value.fiscal_year))


def _marked(value: LineItemValue, swept: Mapping[str, str]) -> LineItemValue:
    if value.line_item in swept:
        return replace(value, detail=swept[value.line_item])
    return _not_reported_for_lack_of_a_line(value)


def _year_ends(values: Sequence[LineItemValue]) -> dict[int, date]:
    return {value.fiscal_year: value.period_end for value in values if value.period_type == ANNUAL}


def _covered_years(checks: Sequence[CheckResult]) -> set[int]:
    return {check.fiscal_year for check in checks if check.name == COVERAGE and check.status == PASS}


CURRENT_ASSET_LINES = {
    "us-gaap:CashAndCashEquivalentsAtCarryingValue", "us-gaap:RestrictedCash",
    "us-gaap:CashCashEquivalentsRestrictedCashAndRestrictedCashEquivalents", "us-gaap:PrepaidTaxes",
    "us-gaap:PrepaidExpenseAndOtherAssetsCurrent", "us-gaap:PrepaidExpenseCurrent",
    *REGISTRY["inventory"].defaults, *REGISTRY["short_term_investments"].defaults,
    "us-gaap:ReceivablesNetCurrent", "us-gaap:AccountsReceivableNetCurrent",
}


def _current_asset_absence(value: LineItemValue, sheet: FiledStatements | None) -> LineItemValue:
    if (value.line_item not in ("inventory", SHORT_TERM_INVESTMENTS) or value.status != UNMAPPED
            or value.expression or value.period_type != ANNUAL or not sheet):
        return value
    end = value.period_end
    total = sheet.value(BALANCE, "us-gaap:AssetsCurrent", end)
    if not total or total <= 0:
        return value
    rows = [r for r in sheet.rows.get(BALANCE, ()) if r.period.end == end and r.value]
    if any(r.unit != "USD" or not r.period.is_instant or r.concept in REGISTRY[value.line_item].defaults
           for r in rows):
        return value
    parts = {r.concept: r for r in rows if sheet.parents.get(BALANCE, {}).get(r.concept) == "us-gaap:AssetsCurrent"}
    if any(len(sheet.amounts(BALANCE, tag, end)) > 1 for tag in parts):
        return value
    if not parts or sum(r.value for r in parts.values()) != total:
        return value
    for tag, row in parts.items():
        if tag in CURRENT_ASSET_LINES:
            continue
        if tag == "us-gaap:OtherAssetsCurrent" and value.line_item == "inventory":
            continue
        if not re.fullmatch(r"deferred (?:other )?costs[ -]+current", row.label, re.IGNORECASE):
            return value
    warnings = ("inventory", "inventories") if value.line_item == "inventory" else (
        *SHORT_TERM_INVESTMENT_WORDS, "treasury bills", "current investments", "securities available for sale")
    if any(_says(_words(row), warnings) for row in rows):
        return value
    return replace(value, status=NOT_REPORTED,
                   detail="no separate line among the reconciled components of current assets")


def mark_balance_sheet_absences(
    values: Sequence[LineItemValue], checks: Sequence[CheckResult], filed: Mapping[int, FiledStatements]
) -> list[LineItemValue]:
    covered_years = _covered_years(checks)
    year_ends = _year_ends(values)
    swept = {
        year: _swept_into_catch_alls(filed[year], year_ends[year], values, year)
        for year in covered_years if year in filed and year in year_ends
    }
    return [
        _marked(value, swept.get(value.fiscal_year, {}))
        if value.period_type == ANNUAL and value.status == UNMAPPED and _on_balance_side(value.line_item)
        and value.fiscal_year in covered_years
        and not note_candidates(REGISTRY[value.line_item], filed.get(value.fiscal_year), value.period_end)
        else _current_asset_absence(value, filed.get(value.fiscal_year))
        for value in values
    ]


def with_unsourced_balance_sheet_lines(
    values: Sequence[LineItemValue], checks: Sequence[CheckResult]
) -> list[LineItemValue]:
    covered_years = _covered_years(checks)
    year_ends = _year_ends(values)
    valued = {(value.line_item, value.fiscal_year) for value in values if value.period_type == ANNUAL}
    return [
        *values,
        *(LineItemValue(line_item, ANNUAL, year, None, year_ends[year], None, NOT_REPORTED, None,
                        _no_line_detail(year))
          for year in sorted(covered_years & year_ends.keys())
          for line_item in REGISTRY if _on_balance_side(line_item) and (line_item, year) not in valued),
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


@dataclass(frozen=True)
class _Doubt:
    about_every_line_item: str | None = None
    by_line_item: Mapping[str, str] = field(default_factory=dict)

    def about(self, line_item: str) -> str | None:
        return self.about_every_line_item or self.by_line_item.get(line_item)


def _doubt(
    end: date, reports: Sequence[FiledStatements], annual: Sequence[LineItemValue], fiscal_year: int
) -> _Doubt:
    most_lines = max((len(valued_balance_leaves(report, end)) for report in reports), default=0)
    if most_lines == 0:
        return _Doubt(f"no filed balance sheet for {end.isoformat()} to check")
    own_sheets = [report for report in reports if len(valued_balance_leaves(report, end)) == most_lines]
    unassigned = min((leaf for sheet in own_sheets for leaf in valued_balance_leaves(sheet, end)
                      if not covering_line_items(annual, sheet, fiscal_year, leaf)), default=None)
    if unassigned is not None:
        return _Doubt(f"{unassigned} on the balance sheet of {end.isoformat()} is not assigned")
    swept: dict[str, str] = {}
    for sheet in own_sheets:
        for line_item, reason in _swept_into_catch_alls(sheet, end, annual, fiscal_year).items():
            swept[line_item] = min(reason, swept.get(line_item, reason))
    return _Doubt(by_line_item=swept)


def _later_quarter_row(
    marked: LineItemValue, quarter: QuarterEnd, doubt: str | None, tag_with_amount: str | None
) -> LineItemValue:
    fiscal_year, fiscal_quarter, end = quarter
    if doubt is not None:
        status, detail = UNMAPPED, doubt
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
                if statements.amounts(statement, tag, end) - {0}), None)
    if tag is not None:
        return replace(value, detail=(
            f"declared not reported, but the filed {statement} statement has a row tagged {tag}"))
    if has_filed_candidate(value, statements):
        return replace(value, detail="a filed row needs review before declaring this line absent")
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
    doubts = {quarter: _doubt(quarter[2], quarterly_reports, annual, latest_year) for quarter in later_quarters}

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
            elif latest_mark is not None and quarter in doubts:
                item_rows.append(_later_quarter_row(
                    latest_mark, quarter, doubts[quarter].about(line_item), _tag_with_amount(tags, facts, end)))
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
