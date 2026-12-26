from collections.abc import Mapping, Sequence
from dataclasses import asdict, dataclass, field
from typing import Literal

PanelType = Literal["line", "bar", "bar_line", "table", "figure", "assumption_actual", "built_table"]
Level = Literal["glance", "trend", "all_data"]
Tab = Literal["overview", "growth-returns", "cash-debt", "sales-mix", "statements", "peers", "insiders"]
Basis = Literal["switches", "annual", "quarterly", "as_filed", "trades"]


class PanelRefused(ValueError):
    def __init__(self, reasons: Sequence[str]) -> None:
        super().__init__("; ".join(reasons))
        self.reasons = tuple(reasons)


class PanelNotFound(LookupError):
    pass


@dataclass(frozen=True)
class FigureName:
    source: str
    name: str


@dataclass(frozen=True)
class SeriesSpec:
    key: str
    label: str | None = None
    figure: FigureName | None = None
    formula: str | None = None
    inputs: Mapping[str, FigureName] = field(default_factory=dict)
    unit: str | None = None
    transform: str | None = None
    period_type: str | None = None
    axis: str | None = None
    role: str | None = None


@dataclass(frozen=True)
class PanelDescription:
    key: str
    type: str
    title: str
    level: Level | None = None
    series: tuple[SeriesSpec, ...] = ()
    stacked: bool = False
    table: str | None = None
    argument: str | None = None
    tab: Tab | None = None


def _given(fields: dict) -> dict:
    return {name: value for name, value in fields.items() if value not in (None, {})}


def description_fields(panel: PanelDescription) -> dict:
    fields = {"type": panel.type, "title": panel.title, "series": [_given(asdict(each)) for each in panel.series]}
    if panel.stacked:
        fields["stacked"] = True
    return fields | _given({"table": panel.table, "argument": panel.argument})
