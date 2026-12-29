import json
from dataclasses import replace

import pytest

from solidus.app.runtime import recheck_statements
from solidus.collection.usecases.collect_company import collect_company
from solidus.collection.usecases.mappings import propose_mapping
from solidus.collection.usecases.resolve_gap import resolve_gap
from solidus.companies.usecases.gaps import active_evidence, company_gaps
from solidus.research_items.usecases.saved_documents import SavedDocumentService
from support.mini_company import MINI_ACCESSION

AMOUNT = "In fiscal 2025, research and development costs were $12 million."
DIVISION = "Operating income for the division was $400."
CONSOLIDATED = "Consolidated operating income for fiscal 2025 was $150."
TAX = "Income tax expense for fiscal 2025 was $900."
ZERO = "No interest expense was incurred in fiscal 2025."
COMBINED = "At year end 2025 operating lease assets are included in other assets and not separately disclosed."
REPORTED = dict(line_item="research_development", outcome="reported", number_as_written="12",
                scale="millions", passage=AMOUNT)


@pytest.fixture
def report(mini_sec, context_mini):
    path = mini_sec / MINI_ACCESSION / "mini-20251231.htm"
    paragraphs = "".join(f"<p>{text}</p>" for text in (AMOUNT, ZERO, COMBINED, TAX, DIVISION, CONSOLIDATED))
    path.write_text(path.read_text().replace("</body>", paragraphs + "</body>"))
    recheck_statements(context_mini, "MINI")
    service = SavedDocumentService(context_mini.storage, context_mini.files)
    reports = service.list_documents(company="MINI", kind="annual_report_full", limit=10, offset=0)
    return reports["documents"][0]["path"]


def _resolve(context, report, **fields):
    claim = {"ticker": "MINI", "document": report, "fiscal_year": 2025, **fields}
    return resolve_gap(context, **claim)


def _annual(reader, item):
    return next(v for v in reader.line_item_values("MINI", 2025) if v.period_type == "FY" and v.line_item == item)


@pytest.mark.parametrize(("claim", "status", "amount"), [
    (REPORTED, "resolved", 12_000_000),
    (dict(line_item="interest_expense", outcome="confirmed_zero", passage=ZERO), "resolved", 0),
    (dict(line_item="operating_lease_assets", outcome="not_separately_disclosed", passage=COMBINED),
     "not_disclosed", None),
])
def test_the_collector_can_find_and_cite_a_passage_that_survives_refresh(context_mini, report, claim, status, amount):
    service = SavedDocumentService(context_mini.storage, context_mini.files)
    hits = service.search_documents(company="MINI", kind=None, path=report, query=claim["passage"], limit=1, offset=0)
    assert hits["passages"]
    reader = context_mini.read_store()
    item = claim["line_item"]
    assert _annual(reader, item).status == "unmapped"

    answer = _resolve(context_mini, report, **claim)
    collect_company(context_mini, ticker="MINI")

    assert answer == {"accepted": True, "reason": None, "value": amount}
    value = _annual(reader, item)
    assert (value.status, value.value, value.expression) == (status, amount, None)
    values = reader.line_item_values("MINI")
    assert not any(g["line_item"] == item and 2025 in g["fiscal_years"]
                   for g in company_gaps(reader, "MINI", values)["line_items"])
    citation, = active_evidence(reader, "MINI", values)
    assert citation["passage"] == claim["passage"] and citation["accession"] == MINI_ACCESSION
    assert not reader.mappings("MINI") and not reader.declarations("MINI")
    assert not _resolve(context_mini, report, **claim)["accepted"]


@pytest.mark.parametrize("change", [
    {"number_as_written": "13"}, {"scale": "billions"}, {"passage": AMOUNT.replace("costs", "expenses")},
    {"outcome": "confirmed_zero"}, {"outcome": "unknown"}, {"fiscal_year": 2024},
    {"line_item": "diluted_shares"}, {"line_item": "cash"}, {"line_item": "short_term_investments"},
    {"line_item": "capex"}, {"ticker": "OTHER"},
])
def test_invalid_or_conflicting_evidence_does_not_change_the_company(context_mini, report, change):
    reader = context_mini.read_store()
    before = reader.line_item_values("MINI")

    answer = _resolve(context_mini, report, **{**REPORTED, **change})

    assert not answer["accepted"] and answer["reason"]
    assert reader.gap_evidence("MINI") == [] and reader.line_item_values("MINI") == before


@pytest.mark.parametrize("changed", ["document", "accession", "latest_accession"])
def test_a_stale_citation_reopens_the_gap(context_mini, report, changed):
    assert _resolve(context_mini, report, **REPORTED)["accepted"]
    store = context_mini.store()
    if changed == "document":
        context_mini.files.save(report, "Revised annual filing")
    else:
        source, = store.gap_evidence("MINI")
        store.save_gap_evidence("MINI", replace(source, **{changed: "older"}))

    collect_company(context_mini, ticker="MINI")

    assert _annual(store, "research_development").status == "unmapped"
    assert not active_evidence(store, "MINI", store.line_item_values("MINI"))


def test_a_filed_tag_blocks_a_contradictory_quote_when_company_facts_skip_one_year(context_mini, mini_sec, report):
    path = mini_sec / "company_facts.json"
    facts = json.loads(path.read_text())
    tax = facts["facts"]["us-gaap"]["IncomeTaxExpenseBenefit"]["units"]
    tax["USD"] = [row for row in tax["USD"] if row["end"] != "2025-12-31"]
    path.write_text(json.dumps(facts))
    collect_company(context_mini, ticker="MINI")
    reader = context_mini.read_store()

    answer = _resolve(context_mini, report, line_item="income_tax_expense", outcome="reported",
                      number_as_written="900", scale="units", passage=TAX)

    assert not answer["accepted"]
    assert _annual(reader, "income_tax_expense").status == "unmapped"
    assert reader.gap_evidence("MINI") == []


def test_a_mapping_that_reopens_a_gap_allows_a_corrected_citation(context_mini, report):
    claim = dict(line_item="operating_income", outcome="reported", scale="units")
    initial = _resolve(context_mini, report, **claim, number_as_written="400", passage=DIVISION)
    mapping = propose_mapping(context_mini, ticker="MINI", line_item="nonoperating_income",
                              expression="us-gaap:InterestIncomeExpenseNonoperatingNet")
    reader = context_mini.read_store()
    reopened = _annual(reader, "operating_income")

    corrected = _resolve(context_mini, report, **claim, number_as_written="150", passage=CONSOLIDATED)
    collect_company(context_mini, ticker="MINI")

    assert initial["accepted"] and mapping.accepted and reopened.status == "unmapped"
    assert corrected["accepted"] and _annual(reader, "operating_income").value == 150
    citation, = active_evidence(reader, "MINI", reader.line_item_values("MINI"))
    assert citation["passage"] == CONSOLIDATED
