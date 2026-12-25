from solidus.panels.ports.facade import PanelStore, Tab
from solidus.panels.usecases.panel_rules import with_defaults
from solidus.panels.usecases.validation import described_template_panel

STANDARD_TEMPLATE = "Standard"


def _series(source: str, name: str, **fields) -> dict:
    return {"key": name, "figure": {"source": source, "name": name}} | fields


def _line_item(name: str, **fields) -> dict:
    return _series("line_item", name, **fields)


def _metric(name: str, **fields) -> dict:
    return _series("metric", name, **fields)


def _tile(key: str, title: str, series: dict) -> dict:
    return {"key": key, "type": "figure", "title": title, "series": [series]}


def _by_breakdown(kind: str) -> dict:
    breakdown = f"{kind}s"
    return {"key": f"revenue_by_{kind}", "type": "bar", "title": f"Revenue by {kind}", "stacked": True,
            "series": [{"key": breakdown, "figure": {"source": "breakdown", "name": f"{breakdown}/*"}}]}


def _built(table: str, title: str, *, key: str | None = None, **fields) -> dict:
    return {"key": key or table, "type": "built_table", "title": title, "table": table} | fields


def _on_tab(tab: Tab, *panels: dict) -> tuple[dict, ...]:
    return tuple(panel | {"tab": tab} for panel in panels)


STANDARD_PANELS: tuple[dict, ...] = (
    *_on_tab(
        "overview",
        _tile("tile_revenue", "Revenue", _line_item("revenue")),
        _tile("tile_operating_margin", "Operating margin", _metric("operating_margin_pct")),
        _tile("tile_roic", "Return on invested capital", _metric("roic_pct")),
        _tile("tile_fcf", "Free cash flow", _metric("fcf")),
        {"key": "revenue_and_margins", "type": "bar_line", "title": "Revenue and margins",
         "series": [_line_item("revenue", axis="bar"), _metric("gross_margin_pct", axis="line"),
                    _metric("operating_margin_pct", axis="line"), _metric("net_margin_pct", axis="line")]},
        _built("quarter_results", "Latest quarter", key="latest_quarter", argument="latest"),
    ),
    *_on_tab(
        "growth-returns",
        {"key": "growth", "type": "line", "title": "Growth",
         "series": [_metric("revenue_growth_pct"), _metric("operating_income_growth_pct"),
                    _metric("net_income_growth_pct"), _metric("eps_growth_pct"), _metric("fcf_growth_pct")]},
        {"key": "returns", "type": "line", "title": "Returns", "series": [_metric("roic_pct"), _metric("roe_pct")]},
        {"key": "per_share", "type": "table", "title": "Per share",
         "series": [_metric("eps"), _metric("fcf_per_share"), _metric("book_value_per_diluted_share"),
                    _line_item("diluted_shares")]},
        _built("returns", "Returns and leverage", key="returns_table"),
        _built("compound_growth", "Compound annual growth"),
    ),
    *_on_tab(
        "cash-debt",
        {"key": "debt", "type": "bar_line", "title": "Debt and cash",
         "series": [_metric("total_debt", axis="bar"), _line_item("cash", axis="bar"),
                    _metric("net_debt_to_ebitda", axis="line")]},
        {"key": "free_cash_flow", "type": "bar_line", "title": "Free cash flow and margin",
         "series": [_metric("fcf", axis="bar"), _line_item("cfo", axis="bar"), _metric("fcf_margin_pct", axis="line")]},
        {"key": "cash_spent", "type": "bar", "title": "Cash spent", "stacked": True,
         "series": [_line_item("capex"), _line_item("acquisitions"), _line_item("buybacks"),
                    _line_item("dividends_paid"), _line_item("debt_repaid")]},
        _built("cash_spent", "Where the cash went", key="cash_spent_table"),
    ),
    *_on_tab(
        "sales-mix",
        _by_breakdown("segment"),
        _by_breakdown("product"),
        _by_breakdown("channel"),
        _by_breakdown("region"),
    ),
    *_on_tab(
        "statements",
        _built("income_statement", "Income statement"),
        _built("balance_sheet", "Balance sheet"),
        _built("cash_flow", "Cash flow"),
        _built("quarterly_results", "Quarterly results"),
        _built("income_statement_as_presented", "Income statement as presented"),
        _built("balance_sheet_as_presented", "Balance sheet as presented"),
        _built("cash_flow_as_presented", "Cash flow statement as presented"),
    ),
    *_on_tab(
        "peers",
        _built("peer_growth", "Growth beside peers"),
        _built("peer_margins", "Margins beside peers"),
        _built("peer_returns", "Returns beside peers"),
    ),
    *_on_tab(
        "insiders",
        _built("insider_transactions", "Insider purchases and sales on the open market"),
    ),
)


def seed_standard_panels(store: PanelStore) -> list[str]:
    template = store.template_named(STANDARD_TEMPLATE)
    if template is None:
        return []
    seeded = store.seeded_keys()
    added = []
    for place, payload in enumerate(STANDARD_PANELS, 1):
        if payload["key"] not in seeded:
            panel = with_defaults(described_template_panel(payload))
            store.save_template_panel(template.id, panel, place)
            store.mark_seeded(panel.key)
            added.append(panel.key)
    return added
