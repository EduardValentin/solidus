from contextlib import closing
from dataclasses import replace
from datetime import date

import pytest

from solidus.companies.ports.facade import NotFound
from solidus.kernel.facade import LineItemValue
from solidus.research_items.ports.facade import ItemRefused
from solidus.research_items.usecases.facade import ResearchService, SECTIONS, STANDARD_JUDGMENTS

SOURCE = [{"kind": "table", "ref": "balance_sheet", "note": ""}]


def read(service, **options):
    arguments = {"company": "MINI", "include_text": False, "limit": 100, "offset": 0, **options}
    return service.read_research(**arguments)


def item_of(service, item):
    return service.read_research_item(company="MINI", item=item)


def revenue(period_type, year, quarter):
    end = date(year, 3 * quarter if quarter else 12, 28)
    return LineItemValue("revenue", period_type, year, quarter, end, 1.0, "resolved", None, "")


def add_periods(ports, *values):
    with closing(ports.storage.open()) as store, store.transaction():
        store.replace_values("MINI", [*store.line_item_values("MINI"), *values])


@pytest.fixture
def service(ports):
    return ResearchService(ports)


def test_every_catalogue_entry_is_listed_in_order_with_its_state(service):
    service.save_section(company="MINI", key="business", body="It sells shoes.")
    service.save_section(company="MINI", key="risks", body="# Risks")
    for target in ("statement:balance_sheet", "panel:3", "panel:12"):
        service.save_judgment(company="MINI", target=target, level="watch", text="Steady.", sources=SOURCE)

    answer = read(service)

    assert answer["latest"] == {"period_end": "2026-06-28", "annual_fiscal_year": 2025}
    assert [item["item"] for item in answer["items"]] == [
        *(f"section:{entry.key}" for entry in SECTIONS),
        "section:calls/FY2026Q1",
        "section:calls/FY2025Q4",
        *(f"judgment:statement:{entry.key}" for entry in STANDARD_JUDGMENTS),
        "judgment:panel:12",
        "judgment:panel:3",
    ]
    items = {item["item"]: item for item in answer["items"]}
    assert items["section:business"] == {
        "item": "section:business", "kind": "section", "title": "Business", "state": "passed", "level": None,
        "shown_with": None, "renewed_by": "annual_report", "needs_renewal": False, "rests_on": "FY2025",
        "findings_count": 0, "words": 3, "saved_at": "2026-12-06T12:00:00+00:00", "run_id": None,
    }
    assert items["section:risks"]["state"] == "has_findings"
    assert items["section:risks"]["findings_count"] == 1
    assert items["section:verdict"] == {
        "item": "section:verdict", "kind": "section", "title": "Verdict", "state": "missing", "level": None,
        "shown_with": None, "renewed_by": "annual_report", "needs_renewal": False, "rests_on": None,
        "findings_count": 0, "words": None, "saved_at": None, "run_id": None,
    }
    balance_sheet = items["judgment:statement:balance_sheet"]
    assert (balance_sheet["kind"], balance_sheet["level"], balance_sheet["shown_with"]) == (
        "judgment", "watch", "balance_sheet")
    assert balance_sheet["title"] == "Balance sheet"
    assert items["judgment:panel:3"]["title"] == "3"
    assert items["judgment:panel:3"]["shown_with"] is None
    assert items["judgment:panel:3"]["renewed_by"] == "quarter"
    assert items["judgment:panel:3"]["rests_on"] == "2026-06-28"


def test_a_saved_call_keeps_its_place_once_its_quarter_is_no_longer_reported(ports, service):
    service.save_section(company="MINI", key="calls/FY2025Q4", body="A quiet call.")
    with closing(ports.storage.open()) as store, store.transaction():
        kept = [value for value in store.line_item_values("MINI") if (value.fiscal_year, value.fiscal_quarter)
                != (2025, 4)]
        store.replace_values("MINI", kept)

    keys = [item["item"] for item in read(service)["items"] if item["item"].startswith("section:calls/")]

    assert keys == ["section:calls/FY2026Q1", "section:calls/FY2025Q4"]


def test_a_refresh_marks_the_section_and_changes_no_text(ports, service):
    service.save_section(company="MINI", key="business", body="It sells shoes.")
    service.save_section(company="MINI", key="call_trends", body="Calls were calm.")
    service.save_section(company="MINI", key="calls/FY2025Q4", body="A quiet call.")
    add_periods(ports, revenue("Q", 2026, 3))

    assert item_of(service, "section:business")["needs_renewal"] is False
    assert item_of(service, "section:call_trends")["needs_renewal"] is True
    assert item_of(service, "section:calls/FY2025Q4")["needs_renewal"] is False
    assert item_of(service, "section:call_trends")["text"] == "Calls were calm."

    add_periods(ports, revenue("FY", 2026, None))

    marked = item_of(service, "section:business")
    assert (marked["needs_renewal"], marked["rests_on"], marked["text"]) == (True, "FY2025", "It sells shoes.")


def test_the_list_is_bounded_and_says_how_many_more(service):
    total = len(SECTIONS) + 2 + len(STANDARD_JUDGMENTS)

    first = read(service, limit=5)
    last = read(service, limit=5, offset=total - 2)

    assert (len(first["items"]), first["more"]) == (5, total - 5)
    assert (len(last["items"]), last["more"]) == (2, 0)
    assert (len(read(service, limit=0)["items"]), len(read(service, limit=-4)["items"])) == (1, 1)
    assert read(service, limit=5, offset=-3) == first
    assert read(service, limit=5, offset=total + 9) == {**first, "items": [], "more": 0}


def test_the_limit_is_held_at_a_hundred(ports, service):
    for panel in range(100):
        service.save_judgment(company="MINI", target=f"panel:{panel}", level="fine", text="Fine.", sources=SOURCE)

    assert len(read(service, limit=500)["items"]) == 100


def test_text_is_given_only_when_asked(service):
    service.save_section(company="MINI", key="business", body="# Shoes")
    service.save_judgment(company="MINI", target="panel:3", level="fine", text="Steady.", sources=SOURCE)
    detail = {"text", "sources", "findings", "fields"}

    assert not any(detail & item.keys() for item in read(service)["items"])

    items = {item["item"]: item for item in read(service, include_text=True)["items"]}
    assert items["section:business"]["text"] == "# Shoes"
    assert items["section:business"]["findings"] == [{"rule": "heading", "line": 1,
                                                      "text": "a section holds no heading"}]
    assert items["judgment:panel:3"]["sources"] == SOURCE
    assert {key: items["section:risks"][key] for key in detail} == {
        "text": None, "sources": [], "findings": [], "fields": {}}


def test_one_item_is_read_with_its_text_or_as_missing(ports, service):
    ports.research.save_section(replace(_saved_section(ports, service), fields={"conclusion": "investable"}))

    assert item_of(service, "section:business")["fields"] == {"conclusion": "investable"}
    assert item_of(service, "judgment:statement:cash_flow_statement")["state"] == "missing"
    assert item_of(service, "section:calls/FY2026Q1")["state"] == "missing"


def _saved_section(ports, service):
    service.save_section(company="MINI", key="business", body="It sells shoes.")
    return ports.research.sections("MINI")[0]


@pytest.mark.parametrize(("item", "reason"), [
    ("business", "item business is not an item; write section:<key> or judgment:<target>"),
    ("section:outlook", "item section:outlook is not an item; write section:<key> or judgment:<target>"),
    ("section:calls/FY2027Q1", "MINI has reported no quarter FY2027Q1; its latest is FY2026Q1"),
    ("judgment:balance_sheet",
     "target balance_sheet is not a target; write statement:<key>, line:<source>:<name>, panel:<id> or kpi:<name>"),
    ("judgment:panel:7", "MINI has no judgment on panel:7; save one with save_judgment"),
])
def test_an_item_that_is_none_is_refused(service, item, reason):
    with pytest.raises(ItemRefused) as refused:
        item_of(service, item)

    assert refused.value.reasons == (reason,)


def test_reading_an_unknown_company_is_not_found(service):
    with pytest.raises(NotFound):
        service.read_research(company="nope", include_text=False, limit=50, offset=0)
    with pytest.raises(NotFound):
        service.read_research_item(company="nope", item="section:business")


def test_a_company_without_a_period_lists_every_entry_as_missing(ports, service):
    with closing(ports.storage.open()) as store, store.transaction():
        store.replace_values("MINI", [])

    answer = read(service)

    assert answer["latest"] is None
    assert {item["state"] for item in answer["items"]} == {"missing"}
