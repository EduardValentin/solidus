"""The assistant's scripted settling, through the tool server and the real projection service."""

from contextlib import closing
from datetime import UTC, date, datetime, timedelta

import pytest

from port_contracts.projection_store import ALL_CASES, nodes_of, projection, save
from fakes import FakeProseCheck, InMemoryProjectionStore, InMemoryStorage, operations_with, Say
from fakes.scripted_assistant import ScriptedAssistant, tool
from solidus.figure_addresses.usecases.facade import FigureService, store_figure_sources
from solidus.kernel.facade import Company, LineItemValue
from solidus.projections.usecases.facade import ProjectionService

COMPANY = "NKE"
NOW = datetime(2026, 12, 26, 9, 0, tzinfo=UTC)
YEAR_END = date(2026, 5, 31)
OWNERS_BASIS = "The owner settled this margin because the company closes its costliest warehouses."
QUESTION = "Raise the base case's gross margin to 45 in FY2027: the costliest warehouses close."
FIRST_REPLY = "Gross margin now starts higher in the base case."


class World:
    """NKE with a proposed projection that lacks nothing to be settled."""

    def __init__(self) -> None:
        storage = InMemoryStorage()
        with closing(storage.open()) as store:
            store.upsert_company(Company(COMPANY, "0000000001", COMPANY, "0531"), NOW)
            store.mark_loaded(COMPANY, NOW)
            store.replace_values(COMPANY, [
                LineItemValue("revenue", "FY", 2026, None, YEAR_END, 900.0, "resolved", None, "")])
            store.set_price(COMPANY, date(2026, 12, 24), 50.0, "test")
        self.minutes = 0
        store = InMemoryProjectionStore()
        self.projections = ProjectionService(
            store, storage, FigureService(storage, store_figure_sources), self._now, FakeProseCheck())
        save(store, projection(COMPANY, cases=ALL_CASES))
        self.projections.set_projection_reasoning(
            company=COMPANY, lens="quality-growth", rationale="Margins hold.",
            basis={node.name: "Costs ease." for node in nodes_of(COMPANY) if node.formula is None})
        self.assistant = ScriptedAssistant(storage, operations_with(projections=self.projections))

    def _now(self) -> datetime:
        self.minutes += 1
        return NOW + timedelta(minutes=self.minutes)

    def stored(self) -> dict:
        return self.projections.read_projection(company=COMPANY)


@pytest.fixture
def world() -> World:
    return World()


def test_the_assistant_settles_through_the_tools(world):
    asked = world.assistant.reply(
        QUESTION,
        tool("read_projection", company=COMPANY),
        tool("set_projection_values", company=COMPANY, case="base",
             values=[{"node": "gross_margin", "fiscal_year": 2027, "value": 45}]),
        tool("set_projection_reasoning", company=COMPANY, basis={"gross_margin": OWNERS_BASIS}),
        Say(FIRST_REPLY), scope="projection")

    changed = world.stored()
    margins = {case["case"]: case["values"]["gross_margin"][0] for case in changed["cases"]}
    bases = {node["name"]: node["basis"] for node in changed["nodes"]}
    assert not [answer for _, answer in asked.answers if "error" in answer]
    assert (margins, changed["state"]) == ({"bull": 40.0, "base": 45.0, "bear": 40.0}, "proposed")
    assert (bases["gross_margin"], bases["revenue"]) == (OWNERS_BASIS, "Costs ease.")

    settled = world.assistant.reply(
        "The assumptions are settled.",
        tool("read_projection", company=COMPANY), tool("settle_projection", company=COMPANY), Say("It is settled."),
        follow_up_to=asked.message_id)

    assert QUESTION in settled.input and FIRST_REPLY in settled.input
    assert [name for name, _ in settled.answers] == ["read_projection", "settle_projection"]
    assert world.stored()["state"] == "settled"


def test_the_assistant_is_given_what_is_missing_when_it_settles_too_early(world):
    tree = [{"name": node.name, "label": node.label, "unit": node.unit, "formula": node.formula,
             "base_value": node.base_value} for node in nodes_of(COMPANY) if node.name != "gross_margin"]
    tree = [{**node, "formula": "revenue / 2"} if node["name"] == "gross_profit" else node for node in tree]
    values = [{"node": node["name"], "fiscal_year": year, "value": 10}
              for node in [*tree, {"name": "warehouses", "formula": None}] if node["formula"] is None
              for year in range(2027, 2032)]
    world.projections.save_projection_tree(
        company=COMPANY, nodes=[*tree, {"name": "warehouses", "label": "Warehouses", "unit": "count"}],
        base_fiscal_year=None, values=dict.fromkeys(ALL_CASES, values))

    [(_, answer)] = world.assistant.reply(
        "The assumptions are settled.", tool("settle_projection", company=COMPANY), scope="projection").answers

    assert answer["reasons"] == [
        "warehouses has no basis, so the projection cannot be settled; write one with set_projection_reasoning"]
    assert world.stored()["state"] == "proposed"
