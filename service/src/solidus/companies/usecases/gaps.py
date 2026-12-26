from collections.abc import Mapping, Sequence

from solidus.collection.ports.facade import StoreReader
from solidus.kernel.facade import (
    BREAKDOWN_NAMES,
    LINE_ITEM_NAMES,
    LineItemValue,
    REGISTRY,
    short_label,
    UNRESOLVED_PROBLEMS,
)

BREAKDOWN_WORDS = {"segments": "segment", "regions": "region", "products": "product", "channels": "sales channel"}


def company_gaps(reader: StoreReader, ticker: str, values: Sequence[LineItemValue]) -> dict:
    """The line items and breakdowns with a gap, and `groups`: what a company is shown of them."""
    unresolved, breakdowns = _unresolved_years(values), _missing_breakdowns(reader, ticker)
    return {"line_items": _line_item_gaps(unresolved), "breakdowns": breakdowns,
            "groups": _groups(unresolved, breakdowns)}


def _unresolved_years(values: Sequence[LineItemValue]) -> dict[str, dict[str, list[int]]]:
    """For each line item with a gap, in the registry's order, the fiscal years of each of its problems."""
    years: dict[str, dict[str, set[int]]] = {}
    for value in values:
        if value.period_type == "FY" and value.status in UNRESOLVED_PROBLEMS:
            years.setdefault(value.line_item, {}).setdefault(value.status, set()).add(value.fiscal_year)
    return {item: {status: sorted(found) for status, found in years[item].items()}
            for item in REGISTRY if item in years}


def _line_item_gaps(unresolved: Mapping[str, Mapping[str, Sequence[int]]]) -> list[dict]:
    return [
        {"line_item": item, "label": short_label(LINE_ITEM_NAMES[item]),
         "problem": "; ".join(UNRESOLVED_PROBLEMS[status] for status in problems),
         "fiscal_years": sorted(set().union(*problems.values()))}
        for item, problems in unresolved.items()
    ]


def _groups(unresolved: Mapping[str, Mapping[str, Sequence[int]]], breakdowns: Sequence[str]) -> list[dict]:
    """One group for each kind of gap there is, under the sentence that the list of companies says too."""
    groups = []
    for status, one, many in (
        ("unmapped", "line item has no source", "line items have no source"),
        ("mismatch", "line item differs from the filed statement", "line items differ from the filed statement"),
    ):
        entries = [{"label": short_label(LINE_ITEM_NAMES[item]), "fiscal_years": problems[status]}
                   for item, problems in unresolved.items() if status in problems]
        groups.append((one, many, entries))
    groups.append(("revenue breakdown is missing", "revenue breakdowns are missing",
                   [{"label": f"No revenue breakdown by {BREAKDOWN_WORDS[name]}", "fiscal_years": []}
                    for name in breakdowns]))
    return [{"sentence": f"{len(entries)} {one if len(entries) == 1 else many}", "entries": entries}
            for one, many, entries in groups if entries]


def _missing_breakdowns(reader: StoreReader, ticker: str) -> list[str]:
    stored = {breakdown.name for breakdown in reader.breakdowns(ticker)}
    declared = set(reader.no_breakdown_declarations(ticker))
    return [name for name in BREAKDOWN_NAMES if name not in stored | declared]
