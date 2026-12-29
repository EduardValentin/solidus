from collections import Counter
from collections.abc import Mapping, Sequence

from solidus.collection.ports.facade import StoreReader
from solidus.kernel.facade import (
    BREAKDOWN_NAMES,
    LINE_ITEM_NAMES,
    LineItemValue,
    MetricValue,
    REGISTRY,
    short_label,
    UNRESOLVED_PROBLEMS,
)

PROBLEMS = {**UNRESOLVED_PROBLEMS, "outside": "source found outside the expected statement"}

BREAKDOWN_WORDS = {"segments": "segment", "regions": "region", "products": "product", "channels": "sales channel"}


def company_gaps(reader: StoreReader, ticker: str, values: Sequence[LineItemValue],
                 metrics: Sequence[MetricValue] = ()) -> dict:
    """The line items and breakdowns with a gap, and `groups`: what a company is shown of them."""
    unresolved = _unresolved_years(values)
    latest = max((v.fiscal_year for v in values if v.period_type == "FY"), default=None)
    breakdowns = _missing_breakdowns(reader, ticker, latest)
    blocked = {}
    for metric in metrics:
        if metric.period_type == "FY" and metric.fiscal_year == latest and metric.value is None:
            for item in metric.inputs:
                blocked.setdefault(item, set()).add(metric.metric)
    return {"line_items": _line_item_gaps(unresolved), "breakdowns": breakdowns,
            "groups": _groups(unresolved, breakdowns, latest, blocked)}


def active_evidence(reader: StoreReader, ticker: str, values: Sequence[LineItemValue]) -> list[dict]:
    active = {(v.line_item, v.fiscal_year, v.status, v.value) for v in values
              if v.period_type == "FY" and not v.expression}
    return [
        {"label": short_label(LINE_ITEM_NAMES[e.line_item]), "fiscal_year": e.fiscal_year,
         "outcome": e.outcome, "value": e.value, "accession": e.accession,
         "passage": e.passage, "scale_passage": e.scale_passage}
        for e in reader.gap_evidence(ticker)
        if (e.line_item, e.fiscal_year, e.status, e.value) in active
    ]


def _unresolved_years(values: Sequence[LineItemValue]) -> dict[str, dict[str, list[int]]]:
    """For each line item with a gap, in the registry's order, the fiscal years of each of its problems."""
    years: dict[str, dict[str, set[int]]] = {}
    for value in values:
        if value.period_type == "FY" and value.status in UNRESOLVED_PROBLEMS:
            problem = "outside" if value.status == "mismatch" and "tagged outside" in value.detail else value.status
            years.setdefault(value.line_item, {}).setdefault(problem, set()).add(value.fiscal_year)
    return {item: {status: sorted(found) for status, found in years[item].items()}
            for item in REGISTRY if item in years}


def _line_item_gaps(unresolved: Mapping[str, Mapping[str, Sequence[int]]]) -> list[dict]:
    return [
        {"line_item": item, "label": short_label(LINE_ITEM_NAMES[item]),
         "problem": "; ".join(PROBLEMS[status] for status in problems),
         "fiscal_years": sorted(set().union(*problems.values()))}
        for item, problems in unresolved.items()
    ]


def _groups(unresolved: Mapping[str, Mapping[str, Sequence[int]]], breakdowns: Sequence[str],
            latest: int | None, blocked: Mapping[str, set[str]]) -> list[dict]:
    """One group for each kind of gap there is, under the sentence that the list of companies says too."""
    groups = []
    for status, one, many in (
        ("unmapped", "line item has no source", "line items have no source"),
        ("outside", "line item has a source outside its statement", "line items have sources outside their statements"),
        ("mismatch", "line item differs from the filed statement", "line items differ from the filed statement"),
    ):
        entries = []
        affected = [(item, problems[status]) for item, problems in unresolved.items() if status in problems]
        for item, years in sorted(affected, key=lambda pair: latest not in pair[1]):
            label = short_label(LINE_ITEM_NAMES[item])
            if latest in years and item in blocked:
                count = len(blocked[item])
                label += f" · needed for {count} FY{latest} {'metric' if count == 1 else 'metrics'}"
            entries.append({"label": label, "fiscal_years": years})
        groups.append((one, many, entries))
    groups.append(("revenue breakdown is missing", "revenue breakdowns are missing",
                   [{"label": f"No revenue breakdown by {BREAKDOWN_WORDS[name]}", "fiscal_years": []}
                    for name in breakdowns]))
    return [{"sentence": f"{len(entries)} {one if len(entries) == 1 else many}", "entries": entries}
            for one, many, entries in groups if entries]


def _missing_breakdowns(reader: StoreReader, ticker: str, latest: int | None) -> list[str]:
    counts = Counter(f.breakdown for f in reader.breakdown_figures(ticker) if f.fiscal_year == latest and f.value)
    stored = {name for name, count in counts.items() if count >= 2}
    declared = set(reader.no_breakdown_declarations(ticker))
    return [name for name in BREAKDOWN_NAMES if name not in stored | declared]
