from collections.abc import Sequence

from solidus.collection.ports.facade import StoreReader
from solidus.kernel.facade import (
    BREAKDOWN_NAMES,
    LINE_ITEM_NAMES,
    LineItemValue,
    REGISTRY,
    short_label,
    UNRESOLVED_PROBLEMS,
)


def company_gaps(reader: StoreReader, ticker: str, values: Sequence[LineItemValue]) -> dict:
    return {"line_items": _line_item_gaps(values), "breakdowns": _missing_breakdowns(reader, ticker)}


def _line_item_gaps(values: Sequence[LineItemValue]) -> list[dict]:
    problems: dict[str, dict[str, None]] = {}
    years: dict[str, set[int]] = {}
    for value in values:
        if value.period_type != "FY" or value.status not in UNRESOLVED_PROBLEMS:
            continue
        problems.setdefault(value.line_item, {})[UNRESOLVED_PROBLEMS[value.status]] = None
        years.setdefault(value.line_item, set()).add(value.fiscal_year)
    return [
        {"line_item": item, "label": short_label(LINE_ITEM_NAMES[item]), "problem": "; ".join(problems[item]),
         "fiscal_years": sorted(years[item])}
        for item in REGISTRY if item in problems
    ]


def _missing_breakdowns(reader: StoreReader, ticker: str) -> list[str]:
    stored = {breakdown.name for breakdown in reader.breakdowns(ticker)}
    declared = set(reader.no_breakdown_declarations(ticker))
    return [name for name in BREAKDOWN_NAMES if name not in stored | declared]
