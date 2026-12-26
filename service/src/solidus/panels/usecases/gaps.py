from collections.abc import Callable, Collection, Iterable, Mapping, Sequence

from solidus.collection.ports.facade import StoreReader
from solidus.kernel.facade import MetricValue
from solidus.panels.ports.facade import FigureName, PanelDescription
from solidus.panels.usecases.periods import period_label

MOST_NAMED = 3
SOURCES_WITH_GAPS = ("line_item", "metric")

# Each gap has its line_item, label, problem and fiscal_years
LineItemGaps = Callable[[StoreReader, str], Sequence[Mapping]]
MetricInputs = Mapping[tuple[str, int], tuple[str, ...]]


def gap_notes(figures: Iterable[FigureName], gaps: Sequence[Mapping], metrics: Sequence[MetricValue],
              answered: Collection[int] | None = None) -> list[dict]:
    """The annual gaps among the line items these figures are or are computed from, each with the fiscal years it
    concerns. `answered` leaves out the years the panel does not answer; a table answers them all."""
    inputs = {(row.metric, row.fiscal_year): row.inputs for row in metrics if row.period_type == "FY"}
    years = {year for gap in gaps for year in gap["fiscal_years"] if answered is None or year in answered}
    used = {(item, year) for figure in figures if figure.source in SOURCES_WITH_GAPS
            for year in years for item in _line_items(figure.name, year, inputs)}
    return [
        {"text": f"{gap['label']}: {gap['problem'].replace('; ', ' or ')} in {_year_ranges(affected)}.",
         "fiscal_years": affected, "kind": "line_item"}
        for gap in gaps
        if (affected := [year for year in gap["fiscal_years"] if (gap["line_item"], year) in used])
    ]


def gap_line(notes: Sequence[Mapping]) -> str | None:
    """The notes in one line, the first three by name."""
    named = [note["text"].removesuffix(".") for note in notes]
    left = len(named) - MOST_NAMED
    if left > 0:
        named = [*named[:MOST_NAMED], f"{left} more line item{'' if left == 1 else 's'}"]
    return "; ".join(named) + "." if named else None


def figures_of(panel: PanelDescription) -> list[FigureName]:
    return [figure for spec in panel.series
            for figure in (spec.inputs.values() if spec.figure is None else (spec.figure,))]


def figures_of_rows(table: Mapping) -> list[FigureName]:
    return [FigureName(**row["figure"]) for row in table["rows"] if row["figure"] is not None]


def _line_items(name: str, year: int, inputs: MetricInputs) -> list[str]:
    if (name, year) not in inputs:
        return [name]
    return [item for each in inputs[name, year] for item in _line_items(each, year, inputs)]


def _year_ranges(years: Iterable[int]) -> str:
    runs: list[list[int]] = []
    for year in sorted(years):
        if runs and runs[-1][-1] == year - 1:
            runs[-1].append(year)
        else:
            runs.append([year])
    named = [_year(run[0]) if len(run) == 1 else f"{_year(run[0])} to {_year(run[-1])}" for run in runs]
    return named[0] if len(named) == 1 else f"{', '.join(named[:-1])} and {named[-1]}"


def _year(year: int) -> str:
    return period_label((year, None))
