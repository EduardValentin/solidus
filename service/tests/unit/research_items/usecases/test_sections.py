from contextlib import closing
from dataclasses import replace
from datetime import UTC, date, datetime

import pytest

from fakes import InMemoryResearchStore, InMemoryStorage
from solidus.figure_addresses.usecases.facade import store_figure_sources
from solidus.kernel.facade import (
    Company,
    InsiderTransaction,
    LineItemValue,
    ProjectionAssumptions,
    ProjectionBase,
    ProjectionCase,
    ProjectionYear,
    TextFigure,
)
from solidus.research_items.ports.facade import Finding
from solidus.research_items.usecases.facade import (
    findings_of,
    reported_quarters,
    ResearchPorts,
    supporting_figures,
)

NOW = datetime(2026, 12, 6, 12, 0, tzinfo=UTC)
MILLION = 1_000_000.0


def line_item(name, period_type, year, quarter, value):
    end = date(year, 3 * quarter if quarter else 12, 28)
    return LineItemValue(name, period_type, year, quarter, end, value, "resolved", None, "")


def text_figure(name, period, value, unit):
    return TextFigure(name, period, value, unit, "MINI/release.txt", "as quoted", "0" * 64)


def projected_case(name, next_revenue):
    year = ProjectionYear(2025, 900 * MILLION, 5 * MILLION, None, None, None, None, None, None, None)
    return ProjectionCase(name, "proposed", ProjectionAssumptions(10, 10, 10, 10, 8, 8, 0, 0, 0, 20),
                          ProjectionBase(year, 20.0, date(2026, 5, 29)),
                          (replace(year, fiscal_year=2026, revenue=next_revenue),) * 5, 0.0, 30.0, 8.4, NOW)


@pytest.fixture
def ports():
    storage = InMemoryStorage()
    with closing(storage.open()) as store, store.transaction():
        for ticker in ("MINI", "PEER"):
            store.upsert_company(Company(ticker, "0000000002", f"{ticker} Corp", "1231"), NOW)
        store.link_peer("MINI", "PEER")
        store.replace_values("MINI", [
            line_item("revenue", "FY", 2024, None, 800 * MILLION),
            line_item("revenue", "FY", 2025, None, 900 * MILLION),
            line_item("revenue", "Q", 2025, 4, 230 * MILLION),
            line_item("revenue", "Q", 2026, 1, 240 * MILLION),
            line_item("revenue", "Q", 2026, 2, None),
            line_item("revenue", "TTM", 2026, 1, 917 * MILLION),
        ])
        store.replace_values("PEER", [
            line_item("revenue", "FY", 2024, None, 500 * MILLION),
            line_item("revenue", "FY", 2025, None, 555 * MILLION),
        ])
        store.replace_insider_transactions("MINI", [
            InsiderTransaction("Jane Doe", "Director", date(2026, 3, 1), "P", "acquired", 100.0, 81.37, True)])
        store.add_text_figure("MINI", text_figure("capex_guidance", "FY2026", 64 * MILLION, "USD"))
        store.add_text_figure("MINI", text_figure("store_target", "by 2030", 73 * MILLION, "USD"))
        store.replace_projection_case("MINI", projected_case("base", 1_234 * MILLION))
    return ResearchPorts(InMemoryResearchStore(), storage, store_figure_sources, lambda: NOW)


def findings(ports, *lines):
    return findings_of("\n".join(lines), 300, supporting_figures(ports, "MINI"), "MINI")


def unsupported(line, text):
    return Finding("unsupported_figure", line, (
        f"{text} is not a stored figure of MINI; correct it from a table or a figure address, "
        "or record it from its document with record_text_figure"))


def test_a_figure_not_stored_is_a_finding_with_its_line(ports):
    assert findings(ports, "Revenue was $900 million.", "", "It invented $901 million.") == (
        unsupported(3, "$901 million"),)


def test_a_figure_of_a_built_table_is_supported(ports):
    assert findings(ports, "A director bought shares at $81.37 per share.") == ()


def test_a_figure_reachable_only_by_address_is_supported(ports):
    assert findings(ports, "Revenue over the last four quarters was $917 million.") == ()


def test_a_text_figure_is_supported(ports):
    assert findings(ports, "Capital spending is guided to $64 million.") == ()


def test_a_text_figure_whose_period_gives_it_no_address_is_supported(ports):
    assert findings(ports, "It plans to spend $73 million by 2030.") == ()


def test_a_peers_figure_outside_the_peer_tables_is_a_finding(ports):
    assert findings(ports, "PEER sold $500 million a year earlier.") == (
        unsupported(1, "$500 million"),)


def test_a_peers_figure_in_a_peer_table_is_supported(ports):
    assert findings(ports, "PEER sold $555 million.") == ()


def test_a_projected_case_is_supported_when_the_other_cases_are_not_stored(ports):
    assert findings(ports, "The base case reaches $1,234 million.") == ()


def test_a_scale_that_cannot_be_read_is_a_finding(ports):
    assert findings(ports, "Revenue was $900 mill.") == (
        Finding("unreadable_scale", 1, "the scale of $900 mill cannot be read; write million or billion in full"),)


def test_a_number_that_takes_its_scale_from_a_neighbour_is_a_finding(ports):
    assert findings(ports, "Revenue went from $800 to $900 million.") == (
        Finding("ambiguous_scale", 1, 'write the scale or "per share" with $800'),)


def test_a_bare_table_cell_is_only_the_finding_of_its_table(ports):
    found = findings(ports, "| $ millions | FY2025 |", "| --- | --- |", "| Revenue | 901 |")
    assert [finding.rule for finding in found] == ["table"]


@pytest.mark.parametrize("lines", [
    ("```", "It invented $901 million.", "```"),
    ("~~~text", "It invented $901 million.", "~~~"),
    ("``` ```", "It invented $901 million.", "```"),
    ("---", "It invented $901 million.", "---"),
])
def test_fenced_code_and_front_matter_hide_no_figure(ports, lines):
    assert unsupported(2, "$901 million") in findings(ports, *lines)


def test_a_figure_on_a_fence_line_is_checked(ports):
    assert findings(ports, "``` It invented $901 million.", "```") == (unsupported(1, "$901 million"),)


def test_findings_of_every_kind_come_in_the_order_of_their_lines(ports):
    found = findings(ports, "It invented $901 million.", "", "# Outlook", "", "It invented $902 million.")
    assert [(finding.rule, finding.line) for finding in found] == [
        ("unsupported_figure", 1), ("heading", 3), ("unsupported_figure", 5)]


def test_the_reported_quarters_come_newest_first_without_one_that_holds_no_value(ports):
    assert reported_quarters(ports, "MINI") == ("FY2026Q1", "FY2025Q4")


def test_one_check_reads_each_kind_of_record_once_per_company(ports, monkeypatch):
    calls = []
    open_reader = ports.storage.open_read_only

    def counting():
        reader = open_reader()
        read = reader.line_item_values
        monkeypatch.setattr(reader, "line_item_values", lambda ticker: calls.append(ticker) or read(ticker))
        return reader

    monkeypatch.setattr(ports.storage, "open_read_only", counting)
    supporting_figures(ports, "MINI")
    assert sorted(calls) == ["MINI", "PEER"]
