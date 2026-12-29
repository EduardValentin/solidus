from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from solidus.panels.ports.facade import Basis, Level, PanelType, Tab


class Size(BaseModel):
    w: int


class LevelSizes(BaseModel):
    glance: Size
    trend: Size
    all_data: Size


class FigureRef(BaseModel):
    source: str
    name: str


class SeriesDescription(BaseModel):
    key: str
    label: str | None
    figure: FigureRef | None
    formula: str | None
    inputs: dict[str, FigureRef]
    unit: str | None
    transform: str | None
    period_type: str | None
    axis: str | None
    role: str | None


class PanelAnswer(BaseModel):
    id: int
    key: str
    type: PanelType
    title: str
    level: Level
    tab: Tab
    basis: Basis | None
    sizes: LevelSizes
    series: list[SeriesDescription]
    stacked: bool
    table: str | None
    argument: str | None
    origin: str
    hidden: bool
    broken: None


class BrokenPanelAnswer(BaseModel):
    """A stored description that no longer validates, returned with whatever it holds."""

    model_config = ConfigDict(extra="allow")

    id: int
    key: str
    type: Any
    title: Any
    level: Level
    tab: Tab
    basis: None
    sizes: LevelSizes
    series: Any
    origin: str
    hidden: bool
    broken: str


class Template(BaseModel):
    id: int
    name: str
    is_default: bool


class Grid(BaseModel):
    columns: int


class HiddenPanel(BaseModel):
    id: int
    key: str
    title: str | None
    level: Level
    tab: Tab


class DefaultPanel(BaseModel):
    id: int
    level: Level
    tab: Tab


class TabName(BaseModel):
    key: Tab
    label: str


class LatestPeriod(BaseModel):
    label: str
    period_end: str | None


class LatestPeriods(BaseModel):
    FY: LatestPeriod | None
    Q: LatestPeriod | None


class LayoutAnswer(BaseModel):
    company: str
    template: Template
    grid: Grid
    latest_periods: LatestPeriods
    tabs: list[TabName]
    panels: list[PanelAnswer | BrokenPanelAnswer]
    hidden: list[HiddenPanel]
    defaults: list[DefaultPanel]
    more: int


class Period(BaseModel):
    fiscal_year: int
    fiscal_quarter: int | None
    period_end: str | None
    label: str
    after_transition: str | None


class Point(BaseModel):
    value: float | None
    status: str
    text: str


class SeriesData(BaseModel):
    key: str
    label: str
    unit: str | None
    axis: str | None
    role: str | None
    figure: FigureRef | None
    missing: str | None
    points: list[Point]


class Cell(BaseModel):
    text: str
    value: float | None
    unit: str | None


class Row(BaseModel):
    figure: FigureRef | None
    cells: list[Cell]


class Table(BaseModel):
    name: str
    title: str
    columns: list[str]
    rows: list[Row]
    preview_rows: list[int]
    notes: list[str]


class LastKnown(BaseModel):
    period: str
    value: float


class Headline(BaseModel):
    label: str
    unit: str | None
    period: str
    value: float | None
    last_known: LastKnown | None
    previous_period: str | None
    previous: float | None
    change_pct: float | None
    history: list[float | None]


class Member(BaseModel):
    label: str
    text: str
    growth_pct: float | None
    share_pct: float | None
    compared_with: str | None


class GapNote(BaseModel):
    text: str
    fiscal_years: list[int]
    kind: Literal["line_item", "year_end"]


class BridgeStep(BaseModel):
    label: str
    start: float
    end: float
    amount: float
    subtotal: bool


class AnnualValuation(BaseModel):
    year: int
    close_date: str
    market_cap: float
    revenue: float | None
    net_income: float | None
    pe: float | None
    ps: float | None
    capital: list[BridgeStep]


class PanelDataAnswer(BaseModel):
    conversion: list[BridgeStep] = Field(default_factory=list)
    valuations: list[AnnualValuation] = Field(default_factory=list)
    panel_id: int
    company: str
    type: Any
    title: Any
    period_type: str
    follows_period_switch: bool
    periods: list[Period]
    more_periods: int
    series: list[SeriesData]
    headline: Headline | None
    members: list[Member] | None
    table: Table | None
    gap: str | None
    gap_notes: list[GapNote] = Field(default_factory=list)
    unavailable: str | None


class PanelLine(BaseModel):
    panel_id: int
    tab: Tab
    panel: str
    label: str
    kind: Literal["panel", "series", "row"]
    key: str | None
    row: int | None
    abbreviations: list[str]
    annual_only: bool


class PanelLinesAnswer(BaseModel):
    company: str
    lines: list[PanelLine]
    more: int


class RemovedAnswer(BaseModel):
    panel_id: int
    removed: bool
