from solidus.panels.ports.facade import PanelStore
from solidus.panels.usecases.panel_rules import with_default_level
from solidus.panels.usecases.validation import described_template_panel

STANDARD_TEMPLATE = "Standard"


def _series(source: str, name: str, **fields) -> dict:
    return {"key": name, "figure": {"source": source, "name": name}} | fields


def _line_item(name: str, **fields) -> dict:
    return _series("line_item", name, **fields)


def _metric(name: str, **fields) -> dict:
    return _series("metric", name, **fields)


STANDARD_PANELS: tuple[dict, ...] = (
    {"key": "tile_revenue", "type": "figure", "title": "Revenue", "series": [_line_item("revenue")]},
    {"key": "revenue_and_margins", "type": "bar_line", "title": "Revenue and margins",
     "series": [_line_item("revenue", axis="bar"), _metric("gross_margin_pct", axis="line"),
                _metric("operating_margin_pct", axis="line"), _metric("net_margin_pct", axis="line")]},
    {"key": "returns", "type": "line", "title": "Returns", "series": [_metric("roic_pct"), _metric("roe_pct")]},
    {"key": "cash_spent", "type": "bar", "title": "Cash spent", "stacked": True,
     "series": [_line_item("capex"), _line_item("acquisitions"), _line_item("buybacks"),
                _line_item("dividends_paid"), _line_item("debt_repaid")]},
    {"key": "per_share", "type": "table", "title": "Per share",
     "series": [_metric("eps"), _metric("fcf_per_share"), _metric("book_value_per_diluted_share"),
                _line_item("diluted_shares")]},
    {"key": "income_statement", "type": "built_table", "title": "Income statement", "table": "income_statement"},
)


def seed_standard_panels(store: PanelStore) -> list[str]:
    template = store.template_named(STANDARD_TEMPLATE)
    if template is None:
        return []
    seeded = store.seeded_keys()
    added = []
    for place, payload in enumerate(STANDARD_PANELS, 1):
        if payload["key"] not in seeded:
            panel = with_default_level(described_template_panel(payload))
            store.save_template_panel(template.id, panel, place)
            store.mark_seeded(panel.key)
            added.append(panel.key)
    return added
