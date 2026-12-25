from collections.abc import Callable, Mapping, Sequence
from contextlib import closing
from datetime import date
from types import MappingProxyType

from fakes import InMemoryStorage
from solidus.figure_addresses.usecases.facade import store_figure_sources
from solidus.kernel.facade import BreakdownFigure, Company, LineItemValue, MetricValue
from solidus.panels.ports.facade import StoredPanel
from solidus.panels.usecases.panel_data import panel_data

MINI = Company("MINI", "0000000002", "Mini Corp", "1231")
Quarter = tuple[int, int]


def series(name: str = "revenue", source: str = "line_item", **fields) -> dict:
    return {"key": name, "figure": {"source": source, "name": name}} | fields


def formula(text: str, *inputs: str, **fields) -> dict:
    return {"key": "computed", "label": "Computed", "unit": "percent", "formula": text,
            "inputs": {name: {"source": "line_item", "name": name} for name in inputs}} | fields


def panel(panel_type: str, *of_series: dict, **fields) -> dict:
    return {"key": "my_panel", "type": panel_type, "title": "My panel", "series": list(of_series)} | fields


def no_table(company: str, spec: str) -> dict:
    raise AssertionError(f"no table was expected, and {spec} was asked for {company}")


def annual(name: str, values: dict[int, float | None], status: str = "resolved") -> list[LineItemValue]:
    return [LineItemValue(name, "FY", year, None, date(year, 12, 31), value, status, None, "")
            for year, value in values.items()]


def quarterly(name: str, values: dict[Quarter, float]) -> list[LineItemValue]:
    return [LineItemValue(name, "Q", year, quarter, date(year, 3 * quarter, 30), value, "resolved", None, "")
            for (year, quarter), value in values.items()]


def members(breakdown: str, values: dict[str, dict[int, float | None]], *,
            shares: Mapping[str, dict[int, float]] = MappingProxyType({}),
            growth: Mapping[str, float] = MappingProxyType({})) -> list[BreakdownFigure]:
    return [BreakdownFigure(breakdown, name, position, year, date(year, 12, 31), value,
                            shares.get(name, {}).get(year), growth.get(name) if value is not None else None)
            for position, (name, by_year) in enumerate(values.items()) for year, value in by_year.items()]


def store(storage: InMemoryStorage, *values: Sequence[LineItemValue], metrics: Sequence[MetricValue] = (),
          breakdowns: Sequence[BreakdownFigure] = ()) -> None:
    with closing(storage.open()) as writer:
        writer.replace_values("MINI", [each for of_name in values for each in of_name])
        writer.replace_metrics("MINI", metrics)
        writer.replace_breakdown_figures("MINI", breakdowns)


def data_of(storage: InMemoryStorage, payload: dict, *, period_type: str = "FY", limit: int = 40,
            table_data: Callable[[str, str], dict] = no_table, title: str | None = None,
            gaps: Sequence[Mapping] = ()) -> dict:
    described = {name: value for name, value in payload.items() if name not in ("key", "level")}
    stored = StoredPanel(7, 1, None, payload["key"], 1, "trend", "overview", described)
    with closing(storage.open_read_only()) as reader, reader.transaction():
        return panel_data(stored, company="MINI", reader=reader, sources=store_figure_sources(reader),
                          table_data=table_data, line_item_gaps=lambda reader, company: gaps, period_type=period_type, limit=limit, title=title)
