from contextlib import closing
from datetime import UTC, date, datetime

from fakes.company_store import InMemoryStorage
from fakes.panel_store import InMemoryPanelStore
from solidus.figure_addresses.usecases.facade import store_figure_sources
from solidus.kernel.facade import Company, LineItemValue
from solidus.panels.usecases.facade import PanelService, seed_standard_panels

BUILT = {
    "name": "income_statement",
    "title": "Income statement",
    "columns": ["", "FY2026"],
    "rows": [{"figure": {"source": "line_item", "name": "revenue"},
              "cells": [{"text": "Revenue", "value": None, "unit": None},
                        {"text": "5", "value": 5e6, "unit": "USD"}]}],
    "preview_rows": [0],
    "notes": ["In millions."],
}


def seeded_panels(*tickers: str) -> tuple[InMemoryPanelStore, PanelService]:
    storage, panels = InMemoryStorage(), InMemoryPanelStore()
    with closing(storage.open()) as store:
        for number, ticker in enumerate(tickers, 1):
            store.upsert_company(Company(ticker, f"{number:010}", ticker, "1231"), datetime(2026, 12, 6, tzinfo=UTC))
            store.replace_values(ticker, [LineItemValue("revenue", "FY", 2026, None, date(2026, 12, 31), 5e6,
                                                        "resolved", None, "")])
    seed_standard_panels(panels)
    return panels, PanelService(panels, storage, store_figure_sources, lambda company, spec: BUILT,
                                lambda company, specs: dict.fromkeys(specs, BUILT), lambda reader, company: [])
