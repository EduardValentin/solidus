from solidus.panels.ports.facade import PanelStore
from solidus.panels.usecases.validation import described_template_panel

STANDARD_TEMPLATE = "Standard"


def _at(x: int, y: int, w: int, h: int) -> dict:
    return {"x": x, "y": y, "w": w, "h": h}


def _series(source: str, name: str, **fields) -> dict:
    return {"key": name, "figure": {"source": source, "name": name}} | fields


def _line_item(name: str, **fields) -> dict:
    return _series("line_item", name, **fields)


def _metric(name: str, **fields) -> dict:
    return _series("metric", name, **fields)


STANDARD_PANELS: tuple[dict, ...] = (
    {"key": "tile_revenue", "type": "figure", "title": "Revenue", "position": _at(0, 0, 3, 2),
     "series": [_line_item("revenue")]},
    {"key": "revenue_and_margins", "type": "bar_line", "title": "Revenue and margins", "position": _at(0, 2, 6, 4),
     "series": [_line_item("revenue", axis="bar"), _metric("gross_margin_pct", axis="line"),
                _metric("operating_margin_pct", axis="line"), _metric("net_margin_pct", axis="line")]},
    {"key": "returns", "type": "line", "title": "Returns", "position": _at(6, 2, 6, 4),
     "series": [_metric("roic_pct"), _metric("roe_pct")]},
    {"key": "cash_spent", "type": "bar", "title": "Cash spent", "position": _at(0, 6, 6, 4), "stacked": True,
     "series": [_line_item("capex"), _line_item("acquisitions"), _line_item("buybacks"),
                _line_item("dividends_paid"), _line_item("debt_repaid")]},
    {"key": "per_share", "type": "table", "title": "Per share", "position": _at(0, 10, 12, 4),
     "series": [_metric("eps"), _metric("fcf_per_share"), _metric("book_value_per_diluted_share"),
                _line_item("diluted_shares")]},
    {"key": "income_statement", "type": "built_table", "title": "Income statement",
     "position": _at(0, 14, 12, 8), "table": "income_statement"},
)


def seed_standard_panels(store: PanelStore) -> list[str]:
    template = store.template_named(STANDARD_TEMPLATE)
    if template is None:
        return []
    seeded = store.seeded_keys()
    added = []
    for payload in STANDARD_PANELS:
        if payload["key"] not in seeded:
            panel = described_template_panel(payload)
            store.save_template_panel(template.id, panel)
            store.mark_seeded(panel.key)
            added.append(panel.key)
    return added
