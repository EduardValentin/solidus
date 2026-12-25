from collections.abc import Mapping
from dataclasses import dataclass
from types import MappingProxyType

from solidus.kernel.facade import TABLE_NAMES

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
class Size:
    w: int
    h: int


@dataclass(frozen=True)
class PanelRule:
    least_series: int
    most_series: int
    default: Size
    smallest: Size
    largest: Size
    most_units: int | None = None
    units_drawn: str = ""


PANEL_RULES: Mapping[str, PanelRule] = MappingProxyType({
    "line": PanelRule(1, 8, Size(6, 4), Size(3, 3), Size(12, 8), 2, "at most two units"),
    BAR: PanelRule(1, 8, Size(6, 4), Size(3, 3), Size(12, 8), 1, "one unit"),
    BAR_LINE: PanelRule(2, 8, Size(6, 4), Size(3, 3), Size(12, 8), 1, "one unit per axis"),
    "table": PanelRule(1, 20, Size(12, 6), Size(4, 3), Size(12, 12)),
    "figure": PanelRule(1, 1, Size(3, 2), Size(2, 2), Size(6, 4)),
    ASSUMPTION_ACTUAL: PanelRule(2, 2, Size(6, 4), Size(3, 3), Size(12, 8), 1, "one unit"),
    BUILT_TABLE: PanelRule(0, 0, Size(12, 8), Size(6, 4), Size(12, 16)),
})


def unit_after(transform: str | None, unit: str | None) -> str | None:
    return unit if transform is None else TRANSFORM_UNITS[transform]
