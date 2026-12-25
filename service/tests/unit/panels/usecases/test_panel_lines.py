import pytest

from fakes import InMemoryPanelStore, InMemoryStorage
from solidus.figure_addresses.usecases.facade import store_figure_sources
from solidus.kernel.facade import MetricValue
from solidus.panels.ports.facade import StoredPanel
from solidus.panels.usecases.facade import PanelService
from support.panel_figures import annual, members, panel, quarterly, series, store


def row(label: str, source: str | None = None, name: str | None = None) -> dict:
    return {"figure": source and {"source": source, "name": name}, "cells": [{"text": label}, {"text": "5"}]}


TABLES = {
    "income_statement": {"rows": [row("Cost of revenue", "line_item", "cost_of_revenue"),
                                  row("Diluted earnings per share (US dollars)", "metric", "eps")]},
    "income_statement_as_presented": {"rows": [row("\u00a0\u00a0Demand creation expense")]},
    "quarter_results FY2026Q1": {"rows": [row("Revenue", "line_item", "revenue")]},
    "revenue_by_segment": {"rows": [row("Europe"), row("Europe, share of total revenue")]},
}


@pytest.fixture
def panels() -> InMemoryPanelStore:
    return InMemoryPanelStore()


@pytest.fixture
def service(panels: InMemoryPanelStore, storage: InMemoryStorage) -> PanelService:
    store(storage, annual("revenue", {2026: 100.0}), quarterly("revenue", {(2026, 1): 25.0}),
          metrics=[MetricValue("roic_pct", "FY", 2026, None, 21.0, ())],
          breakdowns=members("segments", {"Europe": {2026: 100.0}}))
    return PanelService(panels, storage, store_figure_sources, lambda company, spec: TABLES[spec],
                        lambda company, specs: {spec: TABLES[spec] for spec in specs if spec in TABLES},
                        lambda reader, company: [])


def lines(service: PanelService, *payloads: dict, limit: int = 1000) -> list[dict]:
    for number, payload in enumerate(payloads):
        service.save_panel(ticker="MINI", panel=payload | {"key": f"panel_{number}"})
    return service.list_panel_lines(ticker="MINI", limit=limit)["lines"]


def test_a_panel_and_its_series_are_listed_without_values(service):
    payload = panel("line", series(), series("roic_pct", "metric"), title="Returns", tab="growth-returns")

    panel_line, revenue, roic = lines(service, payload)

    shared = {"panel_id": panel_line["panel_id"], "tab": "growth-returns", "panel": "Returns", "row": None}
    assert panel_line == shared | {"label": "Returns", "kind": "panel", "key": "panel_0", "abbreviations": [],
                                   "annual_only": False}
    assert revenue == shared | {"label": "Revenue", "kind": "series", "key": "revenue", "abbreviations": [],
                                "annual_only": False}
    assert roic == shared | {"label": "Return on invested capital", "kind": "series", "key": "roic_pct",
                             "abbreviations": ["roic"], "annual_only": True}


def test_the_rows_of_a_table_are_listed_by_place_with_their_abbreviations(service):
    _, cost, eps = lines(service, panel("built_table", table="income_statement"))

    assert [(each["kind"], each["row"], each["key"], each["abbreviations"], each["annual_only"])
            for each in (cost, eps)] == [
        ("row", 0, "cost_of_revenue", ["COGS"], True), ("row", 1, "eps", ["eps"], True)]


def test_a_filed_line_is_listed_without_its_indent_and_is_not_annual_only(service):
    _, filed = lines(service, panel("built_table", table="income_statement_as_presented"))

    assert (filed["label"], filed["key"], filed["annual_only"]) == ("Demand creation expense", None, False)


def test_the_latest_quarter_is_resolved_and_a_table_that_cannot_be_built_has_no_rows(service):
    found = lines(service, panel("built_table", table="quarter_results", argument="latest"),
                  panel("built_table", table="cash_flow"))

    assert [(each["kind"], each["label"]) for each in found] == [
        ("panel", "My panel"), ("row", "Revenue"), ("panel", "My panel")]


def test_a_breakdown_lists_its_members_once_and_the_other_rows_of_its_table(service):
    segments = {"key": "segments", "figure": {"source": "breakdown", "name": "segments/*"}}

    found = lines(service, panel("bar", segments))

    assert [(each["kind"], each["label"], each["key"], each["row"]) for each in found[1:]] == [
        ("series", "Europe", "segments/Europe", None), ("row", "Europe, share of total revenue", None, 1)]


def test_a_hidden_panel_is_left_out_and_a_new_title_and_tab_are_used(service, panels):
    for key in ("shown", "gone"):
        described = {"type": "figure", "title": key.title(), "series": [series()]}
        panels.put(StoredPanel(50 + len(key), panels.default_template().id, None, key, 1, "glance", "overview",
                               described))
    shown, gone = 55, 54

    service.arrange_layout(ticker="MINI", panels=[
        {"panel_id": gone, "hidden": True}, {"panel_id": shown, "title": "Sales", "tab": "peers"}])

    assert {(each["panel_id"], each["panel"], each["tab"]) for each in lines(service)} == {(shown, "Sales", "peers")}


def test_a_broken_panel_is_listed_by_its_title_alone(service, panels):
    panels.put(StoredPanel(9, None, "MINI", "old", 1, "trend", "overview", {"type": "pie", "title": "Old"}))

    assert [(each["kind"], each["label"]) for each in lines(service)] == [("panel", "Old")]


def test_the_lines_left_out_are_counted(service):
    service.save_panel(ticker="MINI", panel=panel("line", series(), series("roic_pct", "metric")))

    answer = service.list_panel_lines(ticker="MINI", limit=1)

    assert (answer["company"], len(answer["lines"]), answer["more"]) == ("MINI", 1, 2)
