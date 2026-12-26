from datetime import timedelta

import pytest

from port_contracts.projection_store import ALFA, CHANGED_AT, LATER, projection, save
from fakes import FakeProseCheck, InMemoryProjectionStore, InMemoryStorage
from solidus.figure_addresses.usecases.facade import FigureService, store_figure_sources
from solidus.kernel.facade import ProjectionRefused
from solidus.projections.ports.facade import NoProjection
from solidus.projections.usecases.facade import ProjectionService

UNSUPPORTED = "$9 billion is not a stored figure of ALFA; correct it from a table or a figure address"


class Desk:
    def __init__(self):
        storage = InMemoryStorage()
        self.store = InMemoryProjectionStore()
        self.prose = FakeProseCheck()
        self.at = LATER
        figures = FigureService(storage, store_figure_sources)
        self.service = ProjectionService(self.store, storage, figures, lambda: self.at, self.prose)
        save(self.store, projection())

    def set(self, lens=None, rationale=None, basis=None):
        return self.service.set_projection_reasoning(company="alfa", lens=lens, rationale=rationale, basis=basis)

    def refused(self, **given):
        before = self.store.stored(ALFA)
        with pytest.raises(ProjectionRefused) as refusal:
            self.set(**given)
        assert self.store.stored(ALFA) == before
        return list(refusal.value.reasons)


@pytest.fixture
def desk():
    return Desk()


def bases_of(answer):
    return {node["name"]: node["basis"] for node in answer["nodes"] if node["basis"] is not None}


def words(count):
    return " ".join(["sales"] * count)


def test_each_part_given_replaces_and_the_rest_stays(desk):
    desk.set("value", "Sales grow.\n\nMargins hold.", {"revenue": "Stores open.", "gross_margin": "Freight eased."})

    answer = desk.set(basis={"revenue": "Prices rise."})

    assert (answer["lens"], answer["rationale"]) == ("value", "Sales grow.\n\nMargins hold.")
    assert bases_of(answer) == {"revenue": "Prices rise.", "gross_margin": "Freight eased."}
    assert desk.set("growth")["lens"] == "growth"
    assert desk.set(rationale="Sales slow.")["rationale"] == "Sales slow."
    assert desk.service.read_projection(company="ALFA")["lens"] == "growth"


def test_setting_the_reasoning_of_a_settled_projection_changes_it_and_recalculates_nothing(desk):
    settled_at = CHANGED_AT + timedelta(hours=1)
    with desk.store.writing(ALFA) as writer:
        writer.mark_settled(settled_at)
    before = desk.service.read_projection(company="ALFA")

    answer = desk.set("value")

    assert (answer["state"], answer["changed_at"]) == ("changed_since_settled", LATER.isoformat())
    assert (answer["cases"], answer["price"]) == (before["cases"], before["price"])


def test_a_projection_settled_during_the_prose_check_reads_changed_since_settled(desk, monkeypatch):
    settled_at = LATER + timedelta(minutes=1)

    def settle_meanwhile(company, texts):
        with desk.store.writing(company) as writer:
            writer.mark_settled(settled_at)
        desk.at = settled_at + timedelta(minutes=1)
        return [[] for _ in texts]

    monkeypatch.setattr(desk.prose, "findings", settle_meanwhile)

    answer = desk.set(rationale="Sales slow.")

    assert (answer["state"], answer["settled_at"]) == ("changed_since_settled", settled_at.isoformat())
    assert answer["changed_at"] == desk.at.isoformat()


def test_an_unknown_lens_is_refused_with_the_five(desk):
    assert desk.refused(lens="income") == [
        "income is not a lens; use one of growth, quality-growth, value, dividend, speculative"]


def test_a_basis_for_a_computed_node_is_refused(desk):
    assert desk.refused(basis={"gross_profit": "It follows.", "stores": "They open."}) == [
        f"{name} is not an assumption of the tree; a basis is written for an assumption"
        for name in ("gross_profit", "stores")]


def test_a_rationale_with_an_unsupported_figure_is_refused_with_the_finding(desk):
    desk.prose.findings_by_text["Sales reach $9 billion."] = [UNSUPPORTED]

    assert desk.refused(rationale="Sales reach $9 billion.") == [f"rationale: {UNSUPPORTED}"]
    assert desk.prose.checked == [("ALFA", ["Sales reach $9 billion."])]


def test_every_reason_is_listed_at_once(desk):
    desk.prose.findings_by_text["| a |"] = ["a section holds no table; a table is shown by a panel"]

    assert desk.refused(
        lens="income", rationale=words(301), basis={"revenue": words(61), "gross_margin": "| a |", "gross_profit": "x"},
    ) == [
        "income is not a lens; use one of growth, quality-growth, value, dividend, speculative",
        "the rationale has 301 words; write at most 300",
        "the basis of revenue has 61 words; write at most 60",
        "gross_profit is not an assumption of the tree; a basis is written for an assumption",
        "basis of gross_margin: a section holds no table; a table is shown by a panel",
    ]


def test_texts_at_the_limits_are_stored(desk):
    answer = desk.set(rationale=words(300), basis={"revenue": words(60)})

    assert (answer["rationale"], bases_of(answer)) == (words(300), {"revenue": words(60)})


@pytest.mark.parametrize(("given", "reason"), [
    ({}, "give a lens, a rationale or a basis"),
    ({"basis": {}}, "give a lens, a rationale or a basis"),
    ({"rationale": " "}, "the rationale is empty; write it or leave it out"),
    ({"basis": {"revenue": ""}}, "the basis of revenue is empty; write it or leave it out"),
    ({"rationale": 3}, "the rationale is not text"),
    ({"basis": {"revenue": None}}, "the basis of revenue is not text"),
    ({"basis": ["revenue"]}, "basis is not an object; give one text for each assumption"),
])
def test_a_part_that_says_nothing_is_refused(desk, given, reason):
    assert desk.refused(**given) == [reason]
    assert desk.prose.checked == []


def test_a_company_without_a_projection_is_named(desk):
    with pytest.raises(NoProjection, match="^BRAV has no projection$"):
        desk.service.set_projection_reasoning(company="BRAV", lens="value", rationale="x", basis=None)
    assert desk.prose.checked == []
