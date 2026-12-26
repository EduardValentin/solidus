import pytest

from solidus.quarter_updates.usecases.facade import Selectable, selectable

PERIOD_END = "2025-08-31"
OLD = "2025-05-31"


def item(name: str, state: str = "passed", renewed_by: str = "quarter", needs_renewal: bool = False,
         rests_on: str | None = OLD) -> dict:
    return {"item": name, "kind": name.partition(":")[0], "title": name, "state": state, "renewed_by": renewed_by,
            "needs_renewal": needs_renewal, "rests_on": None if state == "missing" else rests_on}


def research(*items: dict) -> dict:
    return {"company": "ACME", "latest": {"period_end": PERIOD_END, "annual_fiscal_year": 2025}, "items": list(items)}


def call(state: str) -> dict:
    return item("section:calls/FY2026Q1", state, "never")


def test_a_missing_call_section_of_the_latest_quarter_is_offered_as_new():
    found = selectable(research(call("missing"), item("section:calls/FY2025Q4", "missing", "never"),
                                item("section:business", renewed_by="annual_report")),
                       "researched", "FY2026Q1")

    assert (found.offered, found.reason, found.quarter, found.period_end) == (True, None, "FY2026Q1", PERIOD_END)
    assert found.call_section == "calls/FY2026Q1"
    assert found.call_trends is True


def test_call_trends_and_quarter_judgments_needing_renewal_are_selectable():
    found = selectable(research(
        call("has_findings"),
        item("section:call_trends", needs_renewal=True),
        item("judgment:statement:insider_transactions", needs_renewal=True),
        item("judgment:statement:working_capital_and_inventory"),
        item("judgment:line:metric:gross margin, adjusted", needs_renewal=True),
    ), "projected", "FY2026Q1")

    assert found.offered is True
    assert found.call_section is None
    assert found.call_trends is True
    assert found.judgments == ("statement:insider_transactions", "line:metric:gross margin, adjusted")


def test_annual_report_items_are_counted_and_not_selectable():
    found = selectable(research(
        call("missing"),
        item("section:business", renewed_by="annual_report", needs_renewal=True),
        item("judgment:statement:balance_sheet", renewed_by="annual_report", needs_renewal=True),
        item("judgment:statement:cash_spent", renewed_by="annual_report"),
    ), "researched", "FY2026Q1")

    assert found.annual_report_items == 2
    assert found.judgments == ()


@pytest.mark.parametrize("sections", [
    (),
    (item("section:business", "missing", "annual_report"), item("section:verdict", renewed_by="annual_report")),
])
def test_a_company_with_only_a_judgment_is_not_offered(sections):
    found = selectable(research(
        call("missing"), *sections, item("judgment:statement:insider_transactions", needs_renewal=True),
    ), "researched", "FY2026Q1")

    assert (found.offered, found.reason) == (False, "ACME has no research yet; start a research run first")


def test_a_company_without_research_is_not_offered():
    for depth in ("loaded", None):
        found = selectable(research(call("missing")), depth, "FY2026Q1")

        assert found == Selectable(
            offered=False, reason="ACME has no research yet; start a research run first", quarter="FY2026Q1",
            period_end=PERIOD_END, call_section=None, call_trends=False, judgments=(), annual_report_items=0)


def test_research_resting_on_the_latest_quarter_is_not_offered():
    items = (call("passed"), item("section:call_trends"),
             item("section:business", renewed_by="annual_report", needs_renewal=True))

    found = selectable(research(*items), "researched", "FY2026Q1")

    assert (found.offered, found.call_section, found.call_trends, found.judgments) == (False, None, False, ())
    assert found.reason == "ACME's research already rests on FY2026Q1"
    assert found.annual_report_items == 1
    assert selectable(research(*items), "researched", None).reason == f"ACME's research already rests on {PERIOD_END}"
