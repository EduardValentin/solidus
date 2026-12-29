from dataclasses import replace
from datetime import date

import pytest

from solidus.app.runtime import recheck_statements
from solidus.collection.usecases.gap_sources import PAGE_SIZE, read_gap_sources
from solidus.collection.usecases.mappings import propose_mapping
from solidus.kernel.records import Period
from support.mini_company import MINI_ACCESSION


def _rows(page):
    return [dict(zip(page["columns"], row, strict=True)) for row in page["rows"]]


def test_one_lookup_groups_repeated_tags_without_rereading_the_sec(context_mini):
    recheck_statements(context_mini, "MINI")
    store = context_mini.store()
    report, = store.filings("MINI")
    prior = replace(report, accession="prior", period_end=date(2024, 12, 31))
    bills = next(row for row in store.filed_rows("MINI", MINI_ACCESSION, "balance") if row.label == "Treasury bills")
    store.replace_filings("MINI", [prior, report])
    store.replace_filed_rows("MINI", 2024, "prior", [replace(bills, period=Period(None, prior.period_end))])

    page = read_gap_sources(replace(context_mini, sec=None), ticker="mini", group="balance")

    assert _rows(page) == [{"source": "statement", "concept": bills.concept, "label": bills.label,
                            "unit": "USD", "is_total": False, "years": [2025, 2024]}]
    assert page["reports"] == {"2025": store.documents("MINI")[0].path}
    assert page["next_offset"] is None and not page["missing_statement"]


def test_a_successful_mapping_removes_the_candidate_from_the_next_lookup(collected_mini):
    before = read_gap_sources(collected_mini, ticker="MINI", group="balance")
    source, = _rows(before)

    receipt = propose_mapping(collected_mini, ticker="MINI", line_item="short_term_investments",
                              expression=source["concept"], fiscal_year_from=2025, fiscal_year_to=2025)
    after = read_gap_sources(collected_mini, ticker="MINI", group="balance")

    assert receipt.accepted
    assert after["rows"] == [] and after["missing_statement"] == [2024]


def test_only_notes_for_open_balance_items_reach_the_collector(collected_mini):
    store = collected_mini.store()
    balance = store.filed_rows("MINI", MINI_ACCESSION, "balance")
    note = replace(next(r for r in balance if r.period.end.year == 2025), statement="note",
                   concept="mini:Lease", label="Operating lease right-of-use assets")
    unrelated = replace(note, concept="mini:Other", label="Other", position=100)
    store.replace_filed_rows("MINI", 2025, MINI_ACCESSION, [*balance, note, unrelated])

    rows = _rows(read_gap_sources(collected_mini, ticker="MINI", group="balance"))

    assert [row["concept"] for row in rows if row["source"] == "note"] == ["mini:Lease"]


def test_statement_pages_have_no_repeated_candidates_or_report_index(context_mini):
    recheck_statements(context_mini, "MINI")
    store = context_mini.store()
    row = next(r for r in store.filed_rows("MINI", MINI_ACCESSION, "income") if r.period.end.year == 2025)
    rows = [replace(row, concept=f"mini:Item{i}", position=i) for i in range(PAGE_SIZE + 1)]
    store.replace_filed_rows("MINI", 2025, MINI_ACCESSION, rows)

    first = read_gap_sources(context_mini, ticker="MINI", group="income")
    second = read_gap_sources(context_mini, ticker="MINI", group="income", offset=first["next_offset"])

    assert len(first["rows"]) == PAGE_SIZE and first["reports"]
    assert "reports" not in second and second["next_offset"] is None
    assert [r["concept"] for r in _rows(first) + _rows(second)] == [r.concept for r in rows]


def test_breakdowns_share_one_read_of_annual_revenue_members(collected_mini):
    store = collected_mini.store()
    annual = store.segments("MINI", MINI_ACCESSION)
    row = annual[0]
    quarter = replace(row, period=Period(date(2025, 10, 1), date(2025, 12, 31)))
    store.replace_segments("MINI", MINI_ACCESSION, [*annual, quarter, replace(row, concept="mini:Costs")])

    page = read_gap_sources(collected_mini, ticker="MINI", group="breakdowns")

    assert page["fiscal_year"] == 2025 and page["revenue"] == 1000
    assert [r["value"] for r in page["rows"]] == [700, 300]


def test_missing_revenue_is_explicit_so_the_agent_cannot_infer_absence(context_mini):
    page = read_gap_sources(context_mini, ticker="MINI", group="breakdowns")

    assert page["unavailable"] and page["rows"] == []


@pytest.mark.parametrize(("group", "offset"), [("all", 0), ("balance", -1)])
def test_bad_lookup_parameters_are_refused(context_mini, group, offset):
    with pytest.raises(ValueError):
        read_gap_sources(context_mini, ticker="MINI", group=group, offset=offset)
