from contextlib import closing
from dataclasses import replace
from datetime import date

import pytest

from solidus.collection.ports.facade import DatabaseBusy
from solidus.companies.ports.facade import NotFound
from solidus.kernel.facade import calling_run, Company, InvalidTicker, RunCaller
from solidus.research_items.ports.facade import Finding, ItemRefused, Stamp
from solidus.research_items.usecases.facade import (
    findings_of,
    reported_quarters,
    ResearchService,
    store_section,
    supporting_figures,
)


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


def save(ports, key="business", body="Revenue was $900 million.", company="mini"):
    return ResearchService(ports).save_section(company=company, key=key, body=body)


def refusals(ports, **changes):
    with pytest.raises(ItemRefused) as refused:
        save(ports, **changes)
    return refused.value.reasons


HIDDEN_PANEL = 14


def off_page(line, panel):
    return f"line {line}: panel {panel} is not on MINI's page; list its panels with company_layout"


def stands_alone(line):
    return f"line {line}: a panel reference stands alone on its line, written [[panel:<id>]]"


def test_a_reference_to_an_unknown_panel_is_refused(ports):
    assert refusals(ports, body="It sells shoes.\n\n[[panel:999999]]\n[[panel:012]]") == (
        off_page(3, "999999"), off_page(4, "012"))
    assert ports.research.sections("MINI") == []


@pytest.mark.parametrize("line", [
    "See [[panel:12]].", "[[panel:12]] [[panel:12]]", "[[Panel:12]]", "[[panel:twelve]]", "- [[PANEL:12]]"])
def test_a_reference_inside_a_sentence_is_refused(ports, line):
    assert refusals(ports, body=f"It sells shoes.\n{line}") == (stands_alone(2),)


def test_a_hidden_panel_may_be_referred_to(ports):
    assert save(ports, body=f"It sells shoes.\n  [[panel:{HIDDEN_PANEL}]]  ")["status"] == "passed"


def test_the_panels_are_asked_only_for_a_company_with_a_period_that_names_one(ports):
    with closing(ports.storage.open()) as store, store.transaction():
        store.upsert_company(Company("NEW", "0000000003", "New Corp", "1231"), ports.now())
    asking = replace(ports, panels_of=lambda company: pytest.fail("asked for the panels"))

    assert save(asking)["status"] == "passed"
    with pytest.raises(ItemRefused) as refused:
        save(asking, company="NEW", body="[[panel:1]]")
    assert refused.value.reasons == ("NEW has no reported period yet; refresh it first",)


def test_a_save_answers_with_the_item_and_the_latest_period(ports):
    assert save(ports) == {
        "item": "section:business", "title": "Business", "status": "passed", "findings": [], "words": 4,
        "word_limit": 300, "period_end": "2026-06-28", "annual_fiscal_year": 2025,
    }
    (stored,) = ports.research.sections("MINI")
    assert (stored.body, dict(stored.fields), stored.stamp, stored.saved_at, stored.run_id) == (
        "Revenue was $900 million.", {}, Stamp(date(2026, 6, 28), 2025), ports.now(), None)


def test_saving_a_key_again_replaces_the_section(ports):
    save(ports)
    save(ports, body="It sells shoes.")
    assert [section.body for section in ports.research.sections("MINI")] == ["It sells shoes."]


def test_a_body_holding_a_table_is_saved_with_a_finding(ports):
    answer = save(ports, body="It sells shoes.\n\n| a |\n| - |")
    assert (answer["status"], answer["findings"]) == ("has_findings", [
        {"rule": "table", "line": 3, "text": "a section holds no table; a table is shown by a panel"}])
    (stored,) = ports.research.sections("MINI")
    assert (stored.status, [finding.rule for finding in stored.findings]) == ("has_findings", ["table"])


def test_a_call_section_is_saved_for_a_reported_quarter(ports):
    answer = save(ports, key="calls/FY2025Q4")
    assert (answer["item"], answer["title"], answer["word_limit"]) == (
        "section:calls/FY2025Q4", "Earnings call FY2025Q4", 400)


def test_a_quarter_the_company_has_not_reported_is_refused(ports):
    assert refusals(ports, key="calls/FY2026Q2") == (
        "MINI has reported no quarter FY2026Q2; its latest is FY2026Q1",)


def test_an_unknown_key_is_refused_with_the_keys(ports):
    assert refusals(ports, key="swot") == (
        "key swot is not a section key; use one of explain_simply, competitive_position, business, customers, "
        "competitors, strategy, risks, management, capital_allocation, call_trends, "
        "or calls/<quarter> such as calls/FY2026Q1",)


def test_the_verdict_key_is_refused(ports):
    assert refusals(ports, key="verdict") == ("verdict is written only by save_verdict",)
    assert ports.research.sections("MINI") == []


def test_the_verdict_is_stored_with_its_fields(ports):
    section = store_section(ports, "MINI", "verdict", "It sells shoes.", {"conclusion": "investable"})
    assert (section.title, dict(section.fields)) == ("Verdict", {"conclusion": "investable"})
    assert ports.research.sections("MINI") == [section]


def test_a_refusal_lists_every_reason(ports):
    with closing(ports.storage.open()) as store, store.transaction():
        store.upsert_company(Company("NEW", "0000000003", "New Corp", "1231"), ports.now())
    with pytest.raises(ItemRefused) as refused:
        save(ports, company="NEW", key="swot", body=" \n")
    assert refused.value.reasons[1:] == (
        "body is empty; write the section's prose", "NEW has no reported period yet; refresh it first")
    assert str(refused.value) == "; ".join(refused.value.reasons)
    assert not isinstance(refused.value, ValueError)


def test_an_unknown_company_is_not_found(ports):
    with pytest.raises(NotFound, match="^NOPE is not loaded; load it with request_load first$"):
        save(ports, company="nope", key="swot")


def test_a_ticker_that_is_no_symbol_is_refused(ports):
    with pytest.raises(InvalidTicker):
        save(ports, company="not a ticker")


def test_saving_locks_the_company_first(ports, monkeypatch):
    open_readers = []
    open_reader = ports.storage.open_read_only

    def tracking():
        reader = open_reader()
        close = reader.close
        open_readers.append(reader)
        monkeypatch.setattr(reader, "close", lambda: open_readers.remove(reader) or close())
        return reader

    def held(section):
        assert open_readers == []
        raise DatabaseBusy

    monkeypatch.setattr(ports.storage, "open_read_only", tracking)
    monkeypatch.setattr(ports.research, "save_section", held)
    with pytest.raises(DatabaseBusy):
        save(ports)


def test_the_calling_run_is_recorded(ports):
    token = calling_run.set(RunCaller(run_id=7, step="write"))
    try:
        save(ports)
    finally:
        calling_run.reset(token)
    assert [section.run_id for section in ports.research.sections("MINI")] == [7]
