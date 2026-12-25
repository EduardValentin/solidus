from collections.abc import Mapping
from dataclasses import dataclass, replace
from types import MappingProxyType
from typing import get_args

from solidus.kernel.facade import TABLE_NAMES
from solidus.panels.ports.facade import Level, PanelDescription

GRID_COLUMNS = 12
LEVELS = get_args(Level)
LEVEL_REASON = f"level must be one of {', '.join(LEVELS)}"

ASSUMPTION_ACTUAL = "assumption_actual"
BAR = "bar"
BAR_LINE = "bar_line"
BUILT_TABLE = "built_table"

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
class PanelRule:
    least_series: int
    most_series: int
    default_level: Level = "trend"
    most_units: int | None = None
    units_drawn: str = ""


PANEL_RULES: Mapping[str, PanelRule] = MappingProxyType({
    "line": PanelRule(1, 8, most_units=2, units_drawn="at most two units"),
    BAR: PanelRule(1, 8, most_units=1, units_drawn="one unit"),
    BAR_LINE: PanelRule(2, 8, most_units=1, units_drawn="one unit per axis"),
    "table": PanelRule(1, 20),
    "figure": PanelRule(1, 1, default_level="glance"),
    ASSUMPTION_ACTUAL: PanelRule(2, 2, most_units=1, units_drawn="one unit"),
    BUILT_TABLE: PanelRule(0, 0),
})


def with_default_level(panel: PanelDescription) -> PanelDescription:
    return replace(panel, level=panel.level or PANEL_RULES[panel.type].default_level)


def unit_after(transform: str | None, unit: str | None) -> str | None:
    return unit if transform is None else TRANSFORM_UNITS[transform]
