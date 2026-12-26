from collections.abc import Callable, Iterator, Sequence
from contextlib import closing, contextmanager
from dataclasses import asdict
from functools import partial

from solidus.collection.ports.facade import Storage, StoreReader
from solidus.figure_addresses.ports.facade import FigureSource, UnknownFigure
from solidus.kernel.facade import calling_run, ticker_symbol
from solidus.panels.ports.facade import PanelNotFound, PanelRefused, PanelStore, StoredPanel
from solidus.panels.usecases.arranging import arrange
from solidus.panels.usecases.gaps import LineItemGaps
from solidus.panels.usecases.held_figures import HeldFigures
from solidus.panels.usecases.latest_periods import latest_periods
from solidus.panels.usecases.layouts import in_order, laid_out, panel_answer, panels_on_page
from solidus.panels.usecases.panel_data import panel_data, table_name, TableData
from solidus.panels.usecases.panel_lines import panel_lines, TablesData
from solidus.panels.usecases.panel_rules import GRID_COLUMNS, with_defaults
from solidus.panels.usecases.validation import described_company_panel, described_template_panel

MOST_PANELS = 200
MOST_LINES = 1_000


class PanelService:
    def __init__(self, panels: PanelStore, storage: Storage,
                 sources_of: Callable[[StoreReader], Sequence[FigureSource]], table_data: TableData,
                 tables_data: TablesData, line_item_gaps: LineItemGaps) -> None:
        self._panels = panels
        self._storage = storage
        self._sources_of = sources_of
        self._table_data = table_data
        self._tables_data = tables_data
        self._line_item_gaps = line_item_gaps

    def company_layout(self, *, ticker: str, limit: int, offset: int) -> dict:
        with self._reading(ticker) as (ticker, reader):
            page = laid_out(self._panels, ticker, self._held(reader, ticker))
            latest = latest_periods(reader, ticker)
        start = max(offset, 0)
        shown = page.panels[start:start + min(max(limit, 1), MOST_PANELS)]
        return {
            "company": ticker,
            "template": asdict(page.template),
            "grid": {"columns": GRID_COLUMNS},
            "latest_periods": latest,
            "tabs": list(page.tabs),
            "panels": list(shown),
            "hidden": list(page.hidden),
            "defaults": list(page.defaults),
            "more": max(len(page.panels) - start - len(shown), 0),
        }

    def list_panel_lines(self, *, ticker: str, limit: int) -> dict:
        with self._reading(ticker) as (company, reader):
            page = in_order(panels_on_page(self._panels, company, self._panels.template_of(company)))
            lines = panel_lines(page, self._held(reader, company), partial(self._tables_data, company),
                                partial(table_name, reader=reader, company=company))
        shown = lines[:min(max(limit, 1), MOST_LINES)]
        return {"company": company, "lines": shown, "more": len(lines) - len(shown)}

    def panel_data(self, *, ticker: str, panel_id: int, period_type: str, limit: int) -> dict:
        with self._reading(ticker) as (company, reader):
            stored = self._on_page(company, panel_id)
            titles = {each.panel_id: each.title for each in self._panels.overrides(company)}
            return panel_data(stored, company=company, reader=reader, sources=self._sources_of(reader),
                              table_data=self._table_data, line_item_gaps=self._line_item_gaps,
                              period_type=period_type, limit=limit, title=titles.get(panel_id))

    def save_panel(self, *, ticker: str, panel: dict) -> dict:
        with self._reading(ticker) as (company, reader):
            described = described_company_panel(panel, company, self._sources_of(reader))
            if described.key not in {each.key for each in self._panels.panels_of_company(company)}:
                described = with_defaults(described)
            return _written(self._panels.save_company_panel(company, described), self._held(reader, company))

    def replace_panel(self, *, ticker: str, panel_id: int, panel: dict) -> dict:
        with self._reading(ticker) as (company, reader):
            stored = self._on_page(company, panel_id)
            self._refuse_a_run_a_template_panel(company, stored)
            payload = {**panel, "key": stored.key}
            if stored.company is None:
                described = described_template_panel(payload)
            else:
                described = described_company_panel(payload, company, self._sources_of(reader))
            return _written(self._panels.replace_panel(panel_id, described), self._held(reader, company))

    def arrange_layout(self, *, ticker: str, order: list[int] | None = None, panels: list[dict] | None = None,
                       reset: bool = False) -> dict:
        company = self._loaded(ticker)
        arrange(self._panels, company, order=order, entries=panels or (), reset=reset)
        return self.company_layout(ticker=company, limit=MOST_PANELS, offset=0)

    def remove_panel(self, *, ticker: str, panel_id: int) -> dict:
        company = self._loaded(ticker)
        if self._panels.panel(panel_id) is not None:
            self._refuse_a_run_a_template_panel(company, self._on_page(company, panel_id))
            self._panels.delete_panel(panel_id)
        return {"panel_id": panel_id, "removed": True}

    @contextmanager
    def _reading(self, ticker: str) -> Iterator[tuple[str, StoreReader]]:
        company = ticker_symbol(ticker)
        with closing(self._storage.open_read_only()) as reader, reader.transaction():
            if reader.known_company(company) is None:
                raise UnknownFigure(f"{company} is not loaded")
            yield company, reader

    def _held(self, reader: StoreReader, company: str) -> HeldFigures:
        return HeldFigures(self._sources_of(reader), company)

    def _loaded(self, ticker: str) -> str:
        with self._reading(ticker) as (company, _):
            return company

    def _on_page(self, company: str, panel_id: int) -> StoredPanel:
        stored = self._panels.panel(panel_id)
        if stored is None:
            raise PanelNotFound(f"no panel {panel_id}")
        if stored.company != company and stored.template_id != self._panels.template_of(company).id:
            raise PanelNotFound(f"panel {panel_id} is not on {company}'s page")
        return stored

    def _refuse_a_run_a_template_panel(self, company: str, stored: StoredPanel) -> None:
        if calling_run.get() is None or stored.company is not None:
            return
        template = self._panels.template_of(company).name
        raise PanelRefused([f"panel {stored.id} belongs to the layout template {template}; "
                            f"a run changes only {company}'s own panels"])


def _written(stored: StoredPanel, held: HeldFigures) -> dict:
    return panel_answer(stored, held, level=stored.level, tab=stored.tab, title=stored.description["title"])
