from contextlib import closing
from dataclasses import replace
from datetime import date

import pytest

from solidus.companies.ports.facade import CompanySigns
from solidus.kernel.facade import LineItemValue
from solidus.research_items.usecases.facade import ResearchService, ResearchSignSource


def signs(ports):
    return ResearchSignSource(ports).signs("MINI")


def save(ports, key, body="It sells shoes."):
    ResearchService(ports).save_section(company="MINI", key=key, body=body)


def new_quarter(ports):
    value = LineItemValue("revenue", "Q", 2026, 3, date(2026, 9, 28), 1.0, "resolved", None, "")
    with closing(ports.storage.open()) as store, store.transaction():
        store.replace_values("MINI", [*store.line_item_values("MINI"), value])


def test_a_passed_item_makes_the_company_researched(ports):
    save(ports, "business")

    assert signs(ports) == CompanySigns("researched", ())


def test_a_passed_judgment_makes_the_company_researched(ports):
    ResearchService(ports).save_judgment(company="MINI", target="panel:3", level="fine", text="Steady.",
                                         sources=[{"kind": "table", "ref": "balance_sheet"}])

    assert signs(ports) == CompanySigns("researched", ())


def test_only_items_with_findings_leave_it_loaded(ports):
    save(ports, "business", "# Shoes")

    assert signs(ports) == CompanySigns(None, ())


def test_items_needing_renewal_are_counted_under_waiting(ports):
    save(ports, "call_trends")
    save(ports, "business")
    ResearchService(ports).save_judgment(company="MINI", target="panel:3", level="fine", text="# Steady",
                                         sources=[{"kind": "table", "ref": "balance_sheet"}])

    new_quarter(ports)

    assert signs(ports) == CompanySigns("researched", ("2 research items need renewal",))


def test_a_company_without_items_is_not_read(ports):
    def refuse_to_open():
        raise AssertionError("the line items were read")

    ports.storage.open_read_only = refuse_to_open

    assert signs(ports) == CompanySigns(None, ())
