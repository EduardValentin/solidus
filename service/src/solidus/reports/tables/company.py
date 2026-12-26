import re
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, replace
from datetime import date

from solidus.figures.facade import a_year_before, GROWTH_FIGURES, is_split_restatement
from solidus.reports.tables.model import BuiltTable, Cell, figure_cell, RowFigure, UNRESOLVED_TEXT
from solidus.kernel.facade import (
    ANNUAL_SPAN_MAX_DAYS,
    CompanyData,
    concepts,
    LINE_ITEM_NAMES,
    LineItemValue,
    METRIC_NAMES,
    METRIC_UNITS,
    MetricValue,
    parse,
    REGISTRY,
    short_label,
    UNRESOLVED_PROBLEMS,
)

Period = tuple[str, int, int | None]

METRIC_PREFIX = "m:"
LATEST_QUARTERS = 8
QUARTER_NAME = re.compile(r"^FY(\d+)Q([1-4])$")
NO_QUARTER_A_YEAR_EARLIER = "A year earlier"
SHARE_SPLIT_NOTE = "Share counts from before a share split are restated on today's share basis."
OTHER_UNIT_TITLES = {"percent": "percentages", "shares": "share counts", "USD per share": "per-share amounts"}

INCOME_STATEMENT_ROWS = (
    "revenue", "m:revenue_growth_pct", "cost_of_revenue", "gross_profit", "m:gross_margin_pct",
    "research_development", "sales_marketing", "general_admin", "selling_general_admin", "operating_income",
    "m:operating_margin_pct", "nonoperating_income", "interest_expense", "pretax_income", "income_tax_expense",
    "net_income", "m:net_margin_pct", "diluted_shares", "m:eps",
)
BALANCE_SHEET_ROWS = (
    "cash", "short_term_investments", "receivables", "inventory", "total_current_assets", "ppe_net",
    "operating_lease_assets", "goodwill", "intangibles", "other_assets", "total_assets", "accounts_payable",
    "deferred_revenue", "current_debt", "total_current_liabilities", "long_term_debt", "other_liabilities",
    "total_liabilities", "book_equity", "other_equity", "total_liabilities_and_equity", "m:total_debt",
    "m:net_debt",
)
CASH_FLOW_ROWS = (
    "cfo", "capex", "m:fcf", "m:fcf_margin_pct", "depreciation_amortization", "sbc", "m:sbc_pct_of_revenue",
    "acquisitions", "buybacks", "dividends_paid", "debt_issued", "debt_repaid",
)
RETURNS_ROWS = (
    "m:nopat", "m:invested_capital", "m:roic_pct", "m:roe_pct", "m:ebitda", "m:net_debt_to_ebitda",
    "m:ebitda_to_interest", "m:fcf_conversion_pct", "m:effective_tax_rate_pct",
)
GROWTH_ROWS = tuple(f"m:{figure}_growth_pct" for figure in GROWTH_FIGURES)
CASH_SPENT_ROWS = (
    "cfo", "capex", "m:fcf", "acquisitions", "buybacks", "dividends_paid", "debt_repaid", "debt_issued", "sbc",
    "diluted_shares",
)
QUARTERLY_ROWS = (
    "revenue", "m:revenue_growth_pct", "m:gross_margin_pct", "m:operating_margin_pct", "net_income", "m:eps", "m:fcf",
)
QUARTER_ROWS = (
    "revenue", "m:revenue_growth_pct", "gross_profit", "m:gross_margin_pct", "operating_income",
    "m:operating_margin_pct", "net_income", "m:net_margin_pct", "diluted_shares", "m:eps", "cfo", "capex", "m:fcf",
)
COMPOUND_COLUMNS = ("growth_3y_pct", "growth_5y_pct", "growth_window_pct")


def _fiscal_years(data: CompanyData) -> list[int]:
    return sorted({v.fiscal_year for v in data.values if v.period_type == "FY"}
                  | {m.fiscal_year for m in data.metrics if m.period_type == "FY"})


def _quarters(data: CompanyData) -> list[tuple[int, int]]:
    return sorted({(v.fiscal_year, v.fiscal_quarter) for v in data.values if v.period_type == "Q"}
                  | {(m.fiscal_year, m.fiscal_quarter) for m in data.metrics if m.period_type == "Q"})


def _lower_first(name: str) -> str:
    return name if name[1:2].isupper() else name[:1].lower() + name[1:]


def joined(items: Sequence[str]) -> str:
    return items[0] if len(items) == 1 else ", ".join(items[:-1]) + " and " + items[-1]


def date_text(day: date) -> str:
    return f"{day.day} {day:%b} {day.year}"


def _concept_text(concept: str, labels: Mapping[str, str]) -> str:
    if concept in labels:
        return labels[concept]
    words = re.sub(r"(?<=[a-z0-9])(?=[A-Z])", " ", concept.split(":")[-1]).split()
    text = " ".join(w if w.isupper() else w.lower() for w in words)
    return text[:1].upper() + text[1:]


def _expression_text(expression: str, labels: Mapping[str, str]) -> str:
    text = ""
    for position, term in enumerate(parse(expression)):
        label = _concept_text(term.concept, labels)
        text += f"-{label}" if position == 0 and term.sign < 0 else label if position == 0 else \
            f"{' - ' if term.sign < 0 else ' + '}{label}"
    return text


@dataclass(frozen=True)
class _Column:
    period: Period
    heading: str


def line_cell(value: LineItemValue | None, unit: str) -> Cell:
    if value is None or value.status in UNRESOLVED_PROBLEMS:
        return figure_cell(None, unit, "unmapped")
    return figure_cell(value.value, unit, value.status)


def _is_multi_concept_computation(value: LineItemValue) -> bool:
    return value.status == "computed" and value.expression is not None and len(concepts(value.expression)) > 1


def _is_split_restatement(value: LineItemValue) -> bool:
    return REGISTRY[value.line_item].unit == "shares" and is_split_restatement(value.detail)


def _metric_note(metric: str, inputs: tuple[str, ...], headings: Sequence[str]) -> str:
    lines = joined([_lower_first(LINE_ITEM_NAMES[name]) for name in inputs])
    return (f"{short_label(METRIC_NAMES[metric])} counts {lines} as zero in {joined(headings)}, "
            f"because the company does not report {'that line' if len(inputs) == 1 else 'those lines'}.")


def zero_counted_notes(metrics_in_columns: Iterable[tuple[MetricValue | None, str]]) -> list[str]:
    zero_counted: dict[tuple[str, tuple[str, ...]], list[str]] = {}
    for metric, heading in metrics_in_columns:
        if metric is not None and metric.inputs_not_reported:
            zero_counted.setdefault((metric.metric, metric.inputs_not_reported), []).append(heading)
    return [_metric_note(metric, inputs, headings) for (metric, inputs), headings in zero_counted.items()]


def _column_ranges(positions: Sequence[int], headings: Sequence[str]) -> str:
    runs: list[list[int]] = []
    for position in positions:
        if runs and runs[-1][-1] == position - 1:
            runs[-1].append(position)
        else:
            runs.append([position])
    return " and ".join(
        headings[run[0]] if len(run) == 1 else f"{headings[run[0]]} to {headings[run[-1]]}" for run in runs)


def _computed_notes(
    name: str, found: Sequence[LineItemValue | None], columns: Sequence[_Column], labels: Mapping[str, str]
) -> list[str]:
    positions_by_expression: dict[str, list[int]] = {}
    for position, value in enumerate(found):
        if value is not None and _is_multi_concept_computation(value) and value.expression is not None:
            positions_by_expression.setdefault(value.expression, []).append(position)
    headings = [column.heading for column in columns]
    notes = []
    for expression, positions in positions_by_expression.items():
        years = f" ({_column_ranges(positions, headings)})" if len(positions) < len(headings) else ""
        notes.append(f"{name}{years} is computed from lines the company reports: "
                     f"{_expression_text(expression, labels)}.")
    return notes


def _table(data: CompanyData, name: str, title: str, row_keys: Sequence[str], columns: Sequence[_Column]) -> BuiltTable:
    values = {(v.line_item, (v.period_type, v.fiscal_year, v.fiscal_quarter)): v for v in data.values}
    metrics = {(m.metric, (m.period_type, m.fiscal_year, m.fiscal_quarter)): m for m in data.metrics}

    rows: list[tuple[Cell, ...]] = []
    row_figures: list[RowFigure] = []
    left_out: list[str] = []
    computed_notes: list[str] = []
    split_restated = False
    for key in row_keys:
        if key.startswith(METRIC_PREFIX):
            metric = key[len(METRIC_PREFIX):]
            unit = METRIC_UNITS[metric]
            cells = tuple(figure_cell(m.value if (m := metrics.get((metric, c.period))) else None, unit)
                          for c in columns)
            rows.append((Cell(METRIC_NAMES[metric]), *cells))
            row_figures.append(RowFigure("metric", metric))
            continue
        unit = REGISTRY[key].unit
        found = [values.get((key, c.period)) for c in columns]
        if columns and all(v is not None and v.status == "not_reported" for v in found):
            left_out.append(_lower_first(LINE_ITEM_NAMES[key]))
            continue
        computed = [v for v in found if v is not None and _is_multi_concept_computation(v)]
        computed_notes.extend(_computed_notes(LINE_ITEM_NAMES[key], found, columns, data.labels))
        split_restated = split_restated or any(v is not None and _is_split_restatement(v) for v in found)
        label = f"{LINE_ITEM_NAMES[key]} (computed)" if computed else LINE_ITEM_NAMES[key]
        rows.append((Cell(label), *(line_cell(v, unit) for v in found)))
        row_figures.append(RowFigure("line_item", key))

    notes = [
        *([f"Not reported by the company: {', '.join(left_out)}."] if left_out else []),
        *computed_notes,
        *([SHARE_SPLIT_NOTE] if split_restated else []),
        *zero_counted_notes((metrics.get((key[len(METRIC_PREFIX):], column.period)), column.heading)
                            for key in row_keys if key.startswith(METRIC_PREFIX) for column in columns),
    ]
    return BuiltTable(name, title, ("", *(c.heading for c in columns)), tuple(rows), tuple(notes),
                      tuple(row_figures))


def _money_title(name: str, row_keys: Sequence[str]) -> str:
    units = {METRIC_UNITS[key[len(METRIC_PREFIX):]] if key.startswith(METRIC_PREFIX) else REGISTRY[key].unit
             for key in row_keys}
    others = [title for unit, title in OTHER_UNIT_TITLES.items() if unit in units]
    return f"{name} (millions of US dollars{f', except {joined(others)}' if others else ''})"


def year_end_change_notes(data: CompanyData) -> tuple[str, ...]:
    return tuple(change.sentence for change in data.year_end_changes)


def _annual(data: CompanyData, name: str, title: str, rows: Sequence[str]) -> BuiltTable:
    columns = [_Column(("FY", year, None), f"FY{year}") for year in _fiscal_years(data)]
    table = _table(data, name, title, rows, columns)
    return replace(table, notes=(*table.notes, *year_end_change_notes(data)))


def income_statement(data: CompanyData) -> BuiltTable:
    return _annual(data, "income_statement", _money_title("Income statement", INCOME_STATEMENT_ROWS), INCOME_STATEMENT_ROWS)


def balance_sheet(data: CompanyData) -> BuiltTable:
    return _annual(data, "balance_sheet", _money_title("Balance sheet", BALANCE_SHEET_ROWS), BALANCE_SHEET_ROWS)


def cash_flow(data: CompanyData) -> BuiltTable:
    return _annual(data, "cash_flow", _money_title("Cash flow", CASH_FLOW_ROWS), CASH_FLOW_ROWS)


def returns(data: CompanyData) -> BuiltTable:
    return _annual(data, "returns", "Returns and leverage (percentages, ratios and millions of US dollars)", RETURNS_ROWS)


def growth(data: CompanyData) -> BuiltTable:
    return _annual(data, "growth", "Growth against the prior year (percent)", GROWTH_ROWS)


def cash_spent(data: CompanyData) -> BuiltTable:
    return _annual(data, "cash_spent", _money_title("Where the cash went", CASH_SPENT_ROWS), CASH_SPENT_ROWS)


def compound_growth(data: CompanyData) -> BuiltTable:
    years = _fiscal_years(data)
    first, latest = (years[0], years[-1]) if years else (0, 0)
    headings = (f"3 years to FY{latest}", f"5 years to FY{latest}", f"FY{first} to FY{latest}")
    latest_values = {(m.metric): m for m in data.metrics if m.period_type == "FY" and m.fiscal_year == latest}
    rows = []
    for figure in GROWTH_FIGURES:
        subject = METRIC_NAMES[f"{figure}_growth_pct"].split(" growth ")[0]
        cells = []
        for suffix in COMPOUND_COLUMNS:
            metric = latest_values.get(f"{figure}_{suffix}")
            cells.append(figure_cell(metric.value if metric else None, "percent"))
        rows.append((Cell(subject), *cells))
    return BuiltTable("compound_growth", "Compound annual growth (percent per year)", ("", *headings),
                      tuple(rows), year_end_change_notes(data))


def quarterly_results(data: CompanyData) -> BuiltTable:
    shown = _quarters(data)[-LATEST_QUARTERS:]
    columns = [_Column(("Q", year, number), f"FY{year} Q{number}") for year, number in shown]
    table = _table(data, "quarterly_results", _money_title("Quarterly results", QUARTERLY_ROWS), QUARTERLY_ROWS, columns)
    ends = sorted(end for quarter, end in _quarter_ends(data).items() if quarter in shown)
    crossed = (change.sentence for change in data.year_end_changes if ends and change.lies_between(ends[0], ends[-1]))
    return replace(table, notes=(*table.notes, *crossed))


def _quarter_ends(data: CompanyData) -> dict[tuple[int, int], date]:
    return {(v.fiscal_year, v.fiscal_quarter): v.period_end for v in data.values if v.period_type == "Q"}


def _quarter_heading(data: CompanyData, year: int, number: int) -> str:
    ends = [v.period_end for v in data.values if (v.period_type, v.fiscal_year, v.fiscal_quarter) == ("Q", year, number)]
    heading = f"FY{year} Q{number}"
    return f"{heading}, ended {date_text(ends[0])}" if ends else heading


def quarter_results(data: CompanyData, quarter: str) -> BuiltTable:
    match = QUARTER_NAME.match(quarter)
    year, number = (int(match.group(1)), int(match.group(2))) if match else (0, 0)
    if (year, number) not in _quarters(data):
        raise ValueError(f"{quarter} is not a stored quarter of {data.ticker}")
    ends = _quarter_ends(data)
    a_year_earlier = a_year_before((year, number), ends)
    moved = a_year_earlier is None and (ends[year, number] - min(ends.values())).days > ANNUAL_SPAN_MAX_DAYS
    shown = [(year, number)] if moved else [(year, number), a_year_earlier or (year - 1, number)]
    columns = [_Column(("Q", *each), _quarter_heading(data, *each)) for each in shown]
    table = _table(data, "quarter_results", _money_title(f"FY{year} Q{number} results", QUARTER_ROWS),
                   QUARTER_ROWS, columns)
    if not moved:
        return table
    return replace(
        table,
        columns=(*table.columns, NO_QUARTER_A_YEAR_EARLIER),
        rows=tuple((*row, Cell(UNRESOLVED_TEXT)) for row in table.rows),
        notes=(*table.notes, f"No quarter ended a year before FY{year} Q{number}, because the company's quarters moved."))


def unresolved_line_items(data: CompanyData) -> BuiltTable:
    problems: dict[str, dict[str, list[int]]] = {}
    for value in data.values:
        if value.period_type == "FY" and value.status in UNRESOLVED_PROBLEMS:
            problems.setdefault(value.line_item, {}).setdefault(UNRESOLVED_PROBLEMS[value.status], []).append(
                value.fiscal_year)
    rows = tuple(
        (Cell(LINE_ITEM_NAMES[item]),
         Cell("; ".join(problems[item])),
         Cell(", ".join(f"FY{y}" for y in sorted({y for years in problems[item].values() for y in years}))))
        for item in REGISTRY if item in problems
    )
    return BuiltTable("unresolved_line_items", "Line items without a resolved figure",
                      ("Line item", "Problem", "Fiscal years"), rows,
                      () if rows else ("Every line item is resolved.",))
