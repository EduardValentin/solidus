from collections.abc import Mapping
from dataclasses import dataclass, replace
from types import MappingProxyType
from typing import get_args

from solidus.kernel.facade import LINE_ITEM_NAMES, METRIC_NAMES, short_label, TABLE_NAMES
from solidus.panels.ports.facade import FigureName, Level, PanelDescription, SeriesSpec, Tab

GRID_COLUMNS = 12
LEVELS = get_args(Level)
LEVEL_REASON = f"level must be one of {', '.join(LEVELS)}"
TABS = get_args(Tab)
TAB_REASON = f"tab must be one of {', '.join(TABS)}"
DEFAULT_TAB: Tab = "overview"
TAB_LABELS: Mapping[Tab, str] = MappingProxyType({
    "overview": "Overview", "growth-returns": "Growth & returns", "cash-debt": "Cash & debt",
    "sales-mix": "Sales mix", "statements": "Statements", "peers": "Peers", "insiders": "Insiders",
})

ASSUMPTION_ACTUAL = "assumption_actual"
BAR = "bar"
BAR_LINE = "bar_line"
BUILT_TABLE = "built_table"
CHARTS = ("line", BAR, BAR_LINE, ASSUMPTION_ACTUAL)

AXES = ("bar", "line")
ROLES = ("assumed", "actual")
SHARE_OF_TOTAL = "share_of_total"
YOY_GROWTH = "yoy_growth"
INDEX_100 = "index_100"
TRANSFORM_UNITS: Mapping[str, str] = MappingProxyType({
    YOY_GROWTH: "percent",
    SHARE_OF_TOTAL: "percent",
    INDEX_100: "index",
})
EVERY_MEMBER = "/*"
LATEST = "latest"
PANEL_TABLES = tuple(name for name in TABLE_NAMES if not name.startswith("projection_"))


@dataclass(frozen=True)
class Size:
    w: int


Sizes = Mapping[Level, Size]


GLANCE_COLUMNS = 3
CHART_COLUMNS = 6
OVERVIEW: Tab = "overview"
OVERVIEW_CHART_COLUMNS = 8
OVERVIEW_TABLE_COLUMNS: Mapping[str, int] = MappingProxyType({"quarter_results": 4})


@dataclass(frozen=True)
class PanelRule:
    least_series: int
    most_series: int
    trend_columns: int = CHART_COLUMNS
    default_level: Level = "trend"
    most_units: int | None = None
    units_drawn: str = ""


PANEL_RULES: Mapping[str, PanelRule] = MappingProxyType({
    "line": PanelRule(1, 8, most_units=2, units_drawn="at most two units"),
    BAR: PanelRule(1, 8, most_units=1, units_drawn="one unit"),
    BAR_LINE: PanelRule(2, 8, most_units=1, units_drawn="one unit per axis"),
    "table": PanelRule(1, 20, GRID_COLUMNS),
    "figure": PanelRule(1, 1, default_level="glance"),
    ASSUMPTION_ACTUAL: PanelRule(2, 2, most_units=1, units_drawn="one unit"),
    BUILT_TABLE: PanelRule(0, 0, GRID_COLUMNS),
})


def rule_of(panel_type: str) -> PanelRule:
    return PANEL_RULES.get(panel_type, PANEL_RULES["table"])


def with_defaults(panel: PanelDescription) -> PanelDescription:
    """Gives a panel that is new the level of its type and the first tab, where it names none."""
    return replace(panel, level=panel.level or rule_of(panel.type).default_level, tab=panel.tab or DEFAULT_TAB)


def is_every_member(figure: FigureName | None) -> bool:
    return figure is not None and figure.source == "breakdown" and figure.name.endswith(EVERY_MEMBER)


def is_bar_over_a_breakdown(panel: PanelDescription) -> bool:
    return panel.type == BAR and bool(panel.series) and is_every_member(panel.series[0].figure)


def plain_label(spec: SeriesSpec) -> str:
    if is_every_member(spec.figure):
        return spec.figure.name.removesuffix(EVERY_MEMBER).capitalize()
    name = spec.figure.name if spec.figure else spec.key
    known = {"line_item": LINE_ITEM_NAMES, "metric": METRIC_NAMES}.get(spec.figure.source if spec.figure else "", {})
    return short_label(known[name]) if name in known else name.replace("_", " ").capitalize()


def sizes_of(panel: PanelDescription, tab: Tab) -> Sizes:
    return {"glance": Size(GLANCE_COLUMNS), "trend": Size(_trend_columns(panel, tab)), "all_data": Size(GRID_COLUMNS)}


def _trend_columns(panel: PanelDescription, tab: Tab) -> int:
    if panel.stacked:
        return GRID_COLUMNS
    if tab == OVERVIEW and panel.type in CHARTS:
        return OVERVIEW_CHART_COLUMNS
    if tab == OVERVIEW and panel.type == BUILT_TABLE:
        return OVERVIEW_TABLE_COLUMNS.get(panel.table, GRID_COLUMNS)
    return rule_of(panel.type).trend_columns


def unit_after(transform: str | None, unit: str | None) -> str | None:
    return unit if transform is None else TRANSFORM_UNITS[transform]
