from dataclasses import replace
from datetime import date

import pytest

from support.mini_company import MINI_ACCESSION
from solidus.figures.annual import AnnualFacts
from solidus.figures.annual_values import AnnualValues
from solidus.figures.filed_statements import build_filed_statements
from solidus.figures.mapping import resolve_sources
from solidus.figures.not_reported import mark_balance_sheet_absences
from solidus.figures.shared_mappings import apply_examples
from solidus.kernel.records import (
    CalculationArc, CheckResult, Fact, InstanceFact, LineItemMapping, MappingExample, Period, PresentationRow, StatementRef,
)

END = date(2025, 12, 31)
PERIOD = Period(None, END)
LEASE = "us-gaap:OperatingLeaseRightOfUseAsset"
LABEL = "Operating lease right-of-use assets, net"
ITEM = "operating_lease_assets"


def report(inputs, tag, label, facts, *, arcs=()):
    return build_filed_statements(
        statements=inputs["statements"], notes=[StatementRef("detail", "Leases")],
        presentation=[*inputs["presentation"], PresentationRow("detail", 1, 0, tag, label),
                      PresentationRow("detail", 2, 0, "us-gaap:OtherAssetsNoncurrent", "Other assets")],
        calculation=[*inputs["calculation"], *arcs], facts=[*inputs["facts"], *facts])


def lease(values):
    return next(v for v in values if v.line_item == ITEM and v.fiscal_year == 2025)


@pytest.mark.parametrize("problem", [
    None, "unit", "dimension", "conflict", "date", "name", "calculation", "company facts", "accession",
])
def test_notes_need_matching_consolidated_evidence(mini_inputs, mini_annual_facts, problem):
    row = InstanceFact(LEASE, "EUR" if problem == "unit" else "USD",
                       Period(None, date(2025, 9, 30)) if problem == "date" else PERIOD, 32,
                       (("axis", "division"),) if problem == "dimension" else ())
    facts = [row, replace(row, value=35)] if problem == "conflict" else [row]
    arcs = []
    if problem == "calculation":
        parent = "us-gaap:OtherAssetsNoncurrent"
        facts.append(replace(row, concept=parent, value=20))
        arcs.append(CalculationArc("detail", parent, LEASE, 1))
    filed = report(mini_inputs, LEASE, "Finance lease assets" if problem == "name" else LABEL, facts, arcs=arcs)
    fact = Fact(LEASE, "USD", PERIOD, 35 if problem == "company facts" else 32,
                "other" if problem == "accession" else MINI_ACCESSION, "10-K", date(2026, 2, 15))
    annual = AnnualValues(AnnualFacts([*mini_annual_facts, fact], 1), {2025: filed})

    result = resolve_sources(annual_values=annual, stored=[])

    assert ITEM not in result.quarterly
    value = lease(result.values)
    if problem:
        assert (value.value, value.status) == (None, "mismatch")
    else:
        assert (value.value, value.status, value.expression) == (32, "resolved", LEASE)
        assert "Leases" in value.detail


@pytest.mark.parametrize("problem", [None, "statement", "label", "sign", "other tag", "conflicting amount"])
def test_a_note_mapping_reuses_only_the_matching_source_in_another_filing(mini_inputs, mini_annual, problem):
    tag = "ex:LeaseAsset"
    fact = InstanceFact(tag, "USD", PERIOD, 42, ())
    facts = [fact, replace(fact, value=54)] if problem == "conflicting amount" else [fact]
    filed = report(mini_inputs, tag, LABEL, facts)
    annual = AnnualValues(mini_annual, {2025: filed})
    direct = resolve_sources(annual_values=annual, stored=[])
    example = MappingExample(ITEM, "prior:Wrong" if problem == "other tag" else "prior:LeaseAsset",
                             "Operating lease right of use assets" if problem == "label" else LABEL,
                             "USD", problem == "sign", False, problem != "statement")

    checked = apply_examples(direct.values, annual, [example])
    marked = mark_balance_sheet_absences(checked, [CheckResult("balance_sheet_coverage", 2025, "pass", "")], annual.filed)

    assert lease(direct.values).status == "unmapped"
    assert (lease(marked).value, lease(marked).status) == ((None, "unmapped") if problem else (42, "resolved"))


def test_a_stored_note_mapping_is_rechecked_and_stays_annual(mini_inputs, mini_annual):
    tag = "ex:LeaseAsset"
    fact = InstanceFact(tag, "USD", PERIOD, 42, ())
    mapping = LineItemMapping(ITEM, tag, 2025, 2025, "agent_note")
    for label, amount in [(LABEL, 42), ("Lease payments", None)]:
        annual = AnnualValues(mini_annual, {2025: report(mini_inputs, tag, label, [fact])})

        result = resolve_sources(annual_values=annual, stored=[mapping])

        assert lease(result.values).value == amount
        assert ITEM not in result.quarterly


def test_a_saved_note_cannot_turn_into_a_different_statement_line(mini_inputs, mini_annual):
    tag = "ex:LeaseAsset"
    fact = InstanceFact(tag, "USD", PERIOD, 92, ())
    filed = report(mini_inputs, tag, LABEL, [fact])
    changed = replace(filed.notes[0].row, statement="balance", label="Finance lease assets")
    updated = replace(filed, rows={"balance": [changed]}, notes=())
    mapping = LineItemMapping(ITEM, tag, 2025, None, "agent_note")

    result = resolve_sources(annual_values=AnnualValues(mini_annual, {2025: updated}), stored=[mapping])

    assert (lease(result.values).value, lease(result.values).status) == (None, "mismatch")
