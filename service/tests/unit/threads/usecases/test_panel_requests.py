"""The assistant's scripted replies, through the tool server and the real services under it."""

import json
from contextlib import closing
from datetime import UTC, date, datetime

import pytest

from fakes import Call, InMemoryKpiStore, InMemoryPanelStore, InMemoryStorage, operations_with
from fakes.scripted_assistant import ScriptedAssistant, tool
from solidus.figure_addresses.usecases.facade import FigureService, store_figure_sources
from solidus.kernel.facade import Company, CompanyDocument, LineItemValue
from solidus.kpis.usecases.facade import KpiFigureSource, KpiPorts, KpiService
from solidus.panels.ports.facade import PanelRefused
from solidus.panels.usecases.facade import PanelService, seed_standard_panels

STORES_DOCUMENT = "NKE/release.txt"
STORES_PASSAGE = "NIKE Direct stores | 1,045"

SALES_PANEL = {"key": "revenue_by_year", "type": "line", "title": "Revenue by year",
               "series": [{"key": "revenue", "figure": {"source": "line_item", "name": "revenue"}}]}
STORES_PANEL = {"key": "direct_stores", "type": "line", "title": "Direct stores",
                "series": [{"key": "direct_stores", "figure": {"source": "kpi", "name": "direct_stores"}}]}
STORES_KPI = {"company": "NKE", "name": "direct_stores", "label": "Direct stores",
              "meaning": "Stores the company runs itself.", "unit": "count", "period_type": "FY",
              "where_reported": "press_release"}
STORES_VALUE = {"company": "NKE", "name": "direct_stores", "period": "FY2026", "number_as_written": "1,045",
                "scale": "units", "document": STORES_DOCUMENT, "passage": STORES_PASSAGE}


class World:
    """NKE with the standard layout and an unlinked LULU, as the assistant's run finds them."""

    def __init__(self) -> None:
        self.storage = InMemoryStorage()
        for ticker, cik in (("NKE", "0000000001"), ("LULU", "0000000002")):
            with closing(self.storage.open()) as store:
                store.upsert_company(Company(ticker, cik, ticker, "0531"), datetime.now(UTC))
                store.mark_loaded(ticker, datetime.now(UTC))
                store.replace_values(ticker, [LineItemValue(
                    "revenue", "FY", 2026, None, date(2026, 5, 31), 46e9, "resolved", None, "")])
        self.panel_store, self.kpi_store = InMemoryPanelStore(), InMemoryKpiStore()
        seed_standard_panels(self.panel_store)
        kpis = KpiPorts(self.kpi_store, self.storage, lambda ticker, path: CompanyDocument(
            path, f"Fiscal 2026\n\n{STORES_PASSAGE}\n", "press_release"))
        self.panels = PanelService(self.panel_store, self.storage, self._figure_sources,
                                   lambda company, spec: {"name": spec},
                                   lambda company, specs: {}, lambda reader, company: [])
        self.assistant = ScriptedAssistant(self.storage, operations_with(
            panels=self.panels, kpis=KpiService(kpis), figures=FigureService(self.storage, self._figure_sources)))

    def _figure_sources(self, reader):
        return *store_figure_sources(reader), KpiFigureSource(self.kpi_store, reader)

    def reply(self, *calls: Call) -> list[tuple[str, dict]]:
        return self.assistant.reply("Show me a panel.", *calls).answers

    def layout(self, ticker: str = "NKE") -> list[dict]:
        return self.panels.company_layout(ticker=ticker, limit=200, offset=0)["panels"]


@pytest.fixture
def world() -> World:
    return World()


def test_the_scripted_agent_is_given_every_reason_of_a_refused_panel(world):
    refused = {**SALES_PANEL, "type": "map", "title": "", "series": [
        {"key": "stores", "figure": {"source": "metric", "name": "nothing"}}]}

    [(_, answer)] = world.reply(tool("save_panel", ticker="NKE", panel=refused))

    with pytest.raises(PanelRefused) as direct:
        world.panels.save_panel(ticker="NKE", panel=refused)
    assert len(direct.value.reasons) >= 2
    assert answer["reasons"] == list(direct.value.reasons)


def test_a_scripted_reply_saves_a_panel_at_the_end_of_the_layout(world):
    before = world.layout()

    (_, figures), (_, saved) = world.reply(
        tool("list_figures", ticker="NKE"), tool("save_panel", ticker="NKE", panel=SALES_PANEL))

    assert "revenue" in json.dumps(figures)
    after = world.layout()
    assert after[:-1] == before
    assert (after[-1]["id"], after[-1]["key"], after[-1]["level"]) == (saved["id"], "revenue_by_year", "trend")


def test_a_scripted_reply_defines_a_kpi_records_a_value_and_saves_the_panel(world):
    answers = world.reply(
        tool("define_kpi", **STORES_KPI), tool("record_kpi_value", **STORES_VALUE),
        tool("save_panel", ticker="NKE", panel=STORES_PANEL))

    assert not [answer for _, answer in answers if "error" in answer]
    assert len(world.assistant.runs.list("NKE", None, False, 10, 0)[0]) == 1
    [value] = world.kpi_store.values("NKE", "direct_stores")
    assert (value.value, value.origin, value.document) == (1045, "agent", STORES_DOCUMENT)
    panel = world.layout()[-1]
    assert panel["key"] == "direct_stores"
    data = world.panels.panel_data(ticker="NKE", panel_id=panel["id"], period_type="FY", limit=5)
    assert [point["value"] for point in data["series"][0]["points"]] == [1045]


def test_a_value_that_fails_verification_stores_nothing_and_no_panel(world):
    before = world.layout()

    _, (_, answer) = world.reply(
        tool("define_kpi", **STORES_KPI),
        tool("record_kpi_value", **{**STORES_VALUE, "number_as_written": "2,000"}))

    assert answer["reasons"]
    assert world.kpi_store.definition("NKE", "direct_stores") is not None
    assert world.kpi_store.values("NKE") == []
    assert world.layout() == before


def test_a_panel_for_another_company_is_refused_by_the_run_scope(world):
    before = world.layout(), world.layout("LULU")

    answers = world.reply(
        tool("save_panel", ticker="LULU", panel=SALES_PANEL),
        tool("define_kpi", **{**STORES_KPI, "company": "LULU"}))

    refusal = "run 1 works on NKE and may write only to it and its linked peers (none); LULU is neither"
    assert [answer for _, answer in answers] == [{"error": refusal}, {"error": refusal}]
    assert (world.layout(), world.layout("LULU")) == before
    assert world.kpi_store.definitions("LULU") == []


def test_a_refused_panel_leaves_the_layout_unchanged(world):
    before = world.layout()

    [(_, answer)] = world.reply(tool("save_panel", ticker="NKE", panel={**SALES_PANEL, "type": "map"}))

    assert answer["reasons"]
    assert world.layout() == before


def test_a_panel_is_replaced_and_then_removed(world):
    before = world.layout()
    world.reply(tool("save_panel", ticker="NKE", panel=SALES_PANEL))
    panel_id = world.layout()[-1]["id"]

    world.reply(tool("company_layout", ticker="NKE"),
                tool("replace_panel", ticker="NKE", panel_id=panel_id, panel={**SALES_PANEL, "title": "Sales"}))

    assert [(panel["id"], panel["title"]) for panel in world.layout()[len(before):]] == [(panel_id, "Sales")]

    world.reply(tool("remove_panel", ticker="NKE", panel_id=panel_id))

    assert world.layout() == before
