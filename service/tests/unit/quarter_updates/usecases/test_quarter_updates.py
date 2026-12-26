import pytest

from solidus.kernel.facade import InvalidTicker
from solidus.quarter_updates.ports.facade import CompanyNotLoaded
from solidus.quarter_updates.usecases.facade import QuarterPorts, QuarterUpdateService


def item(name: str, state: str = "passed", renewed_by: str = "quarter", needs_renewal: bool = False,
         title: str | None = None) -> dict:
    return {"item": name, "kind": name.partition(":")[0], "title": title or name, "state": state,
            "renewed_by": renewed_by, "needs_renewal": needs_renewal,
            "rests_on": None if state == "missing" else "2025-05-31"}


ITEMS = [
    item("section:calls/FY2026Q1", "missing", "never", title="Earnings call FY2026Q1"),
    item("section:call_trends", needs_renewal=True, title="Trends across earnings calls"),
    item("judgment:statement:insider_transactions", needs_renewal=True, title="Insider transactions"),
    item("section:business", renewed_by="annual_report", needs_renewal=True),
]


def service(items: list[dict] = ITEMS, *, loaded: bool = True, depth: str = "researched") -> QuarterUpdateService:
    research = {"company": "ACME", "latest": {"period_end": "2025-08-31", "annual_fiscal_year": 2025}, "items": items}
    return QuarterUpdateService(QuarterPorts(
        research=lambda ticker: research if loaded else None,
        depth=lambda ticker: depth,
        latest_quarter=lambda ticker: "FY2026Q1",
        kpis_waiting=lambda ticker: [("stores", "Stores opened")],
        budget_usd=4.5,
    ))


def test_the_preview_lists_waiting_kpis_and_the_budget():
    preview = service().preview_quarter_update(ticker="acme")

    assert preview["company"] == "ACME"
    assert (preview["offered"], preview["reason"], preview["quarter"], preview["period_end"]) == (
        True, None, "FY2026Q1", "2025-08-31")
    assert preview["kpis_waiting"] == [{"name": "stores", "label": "Stores opened"}]
    assert preview["budget_usd"] == 4.5
    assert preview["annual_report_items"] == 1
    assert preview["annual_report_note"] == (
        "1 items wait for a research run, because they are renewed by the annual report")


def test_everything_selectable_is_selected():
    preview = service().preview_quarter_update(ticker="ACME")

    assert preview["sections"] == [
        {"key": "calls/FY2026Q1", "title": "Earnings call FY2026Q1", "why": "new", "rests_on": None,
         "selected": True},
        {"key": "call_trends", "title": "Trends across earnings calls", "why": "needs renewal",
         "rests_on": "2025-05-31", "selected": True},
    ]
    assert preview["judgments"] == [
        {"target": "statement:insider_transactions", "title": "Insider transactions", "rests_on": "2025-05-31",
         "selected": True},
    ]


def test_a_preview_that_offers_nothing_says_why():
    preview = service(depth="loaded").preview_quarter_update(ticker="ACME")

    assert (preview["offered"], preview["sections"], preview["judgments"]) == (False, [], [])
    assert preview["reason"] == "ACME has no research yet; start a research run first"
    assert preview["annual_report_note"] is None


def test_a_company_not_loaded_is_refused_with_what_to_do():
    with pytest.raises(CompanyNotLoaded, match="^ACME is not loaded; load it with request_load first$"):
        service(loaded=False).preview_quarter_update(ticker="ACME")


def test_a_ticker_that_is_none_is_refused():
    with pytest.raises(InvalidTicker):
        service().preview_quarter_update(ticker="not a ticker")
