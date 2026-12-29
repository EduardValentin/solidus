from contextlib import closing

import pytest

from solidus.collection.usecases.breakdowns import propose_breakdown
from solidus.collection.usecases.collect_company import collect_company
from solidus.collection.usecases.gap_sources import read_gap_sources
from solidus.collection.usecases.no_breakdown import declare_no_breakdown
from solidus.collection.usecases.report_tables import read_table
from solidus.companies.usecases.gaps import company_gaps
from support.mini_company import also_filed_by_region, MINI_ACCESSION

NORTH_SOUTH = [{"name": "North", "tags": ["mini:NorthMember"]}, {"name": "South", "tags": ["mini:SouthMember"]}]
NOT_A_NAME = "name sizes is not a breakdown name; use one of segments, regions, products, channels"
SAVED = "MINI has a saved breakdown named segments; a company that reports one cannot be declared to report none"
SETTLED = ("the filed rows of MINI settle {} by adding up to revenue; "
           "refresh the company and the service saves it")


def missing_breakdowns(context):
    with closing(context.read_store()) as store:
        return company_gaps(store, "MINI", store.line_item_values("MINI"))["breakdowns"]


def declared(context):
    with closing(context.read_store()) as store:
        return store.no_breakdown_declarations("MINI")


def test_a_declared_name_is_no_longer_a_gap(collected_mini):
    result = declare_no_breakdown(collected_mini, ticker="mini", name="channels")

    assert result.to_dict() == {"accepted": True, "reasons": [], "name": "channels"}
    assert missing_breakdowns(collected_mini) == ["regions", "products"]


def test_an_unknown_name_is_refused_with_the_names(collected_mini):
    collected_mini.sec.fail_on = {"company_facts.json"}

    result = declare_no_breakdown(collected_mini, ticker="MINI", name="sizes")

    assert result.to_dict() == {"accepted": False, "reasons": [NOT_A_NAME], "name": "sizes"}
    assert declared(collected_mini) == []


def test_a_name_with_a_saved_breakdown_is_refused(collected_mini, mini_sec):
    also_filed_by_region(mini_sec)
    assert propose_breakdown(collected_mini, ticker="MINI", name="regions", members=NORTH_SOUTH,
                             fiscal_year_from=2025).accepted

    result = declare_no_breakdown(collected_mini, ticker="MINI", name="regions")

    assert result.reasons == [SAVED.replace("segments", "regions"), SETTLED.format("regions")]
    assert declared(collected_mini) == []


def test_a_name_the_rule_settles_is_refused(collected_mini, mini_sec):
    also_filed_by_region(mini_sec)

    result = declare_no_breakdown(collected_mini, ticker="MINI", name="regions")

    assert (result.accepted, result.reasons) == (False, [SETTLED.format("regions")])
    assert declared(collected_mini) == []


def test_every_reason_is_listed_at_once(collected_mini):
    result = declare_no_breakdown(collected_mini, ticker="MINI", name="segments")

    assert result.reasons == [SAVED, SETTLED.format("segments")]


def test_a_company_the_sec_does_not_list_is_refused(context_mini):
    result = declare_no_breakdown(context_mini, ticker="GHOST", name="channels")

    assert result.reasons == ["GHOST is not a ticker the SEC lists"]


def test_a_company_that_was_never_loaded_is_refused(context_mini):
    result = declare_no_breakdown(context_mini, ticker="MINI", name="channels")

    assert result.to_dict() == {
        "accepted": False, "reasons": ["MINI is not loaded; load it with request_load first"], "name": "channels"}
    assert declared(context_mini) == []


def test_declaring_twice_changes_nothing_further(collected_mini):
    first = declare_no_breakdown(collected_mini, ticker="MINI", name="channels")

    assert declare_no_breakdown(collected_mini, ticker="MINI", name="channels") == first
    assert declared(collected_mini) == ["channels"]


def test_a_refresh_keeps_the_declaration(collected_mini):
    declare_no_breakdown(collected_mini, ticker="MINI", name="channels")

    collect_company(collected_mini, ticker="MINI")

    assert declared(collected_mini) == ["channels"]
    assert missing_breakdowns(collected_mini) == ["regions", "products"]


def test_a_breakdown_saved_later_wins(collected_mini, mini_sec):
    declare_no_breakdown(collected_mini, ticker="MINI", name="regions")

    also_filed_by_region(mini_sec)
    assert propose_breakdown(collected_mini, ticker="MINI", name="regions", members=NORTH_SOUTH,
                             fiscal_year_from=2025).accepted
    with closing(collected_mini.read_store()) as store:
        assert [each.name for each in store.breakdowns("MINI")] == ["segments", "regions"]
    assert missing_breakdowns(collected_mini) == ["products", "channels"]


def test_the_rule_still_saves_a_breakdown_of_a_declared_name(collected_mini, mini_sec):
    assert declare_no_breakdown(collected_mini, ticker="MINI", name="regions").accepted
    also_filed_by_region(mini_sec)

    receipt = collect_company(collected_mini, ticker="MINI")

    assert receipt.chosen_breakdowns == ["regions"]
    with closing(collected_mini.read_store()) as store:
        assert [each.name for each in store.breakdowns("MINI")] == ["segments", "regions"]
        assert {figure.breakdown for figure in store.breakdown_figures("MINI")} == {"segments", "regions"}
    assert declared(collected_mini) == []
    assert missing_breakdowns(collected_mini) == ["products", "channels"]


def test_an_unparsed_annual_report_cannot_establish_a_missing_breakdown(context_mini, mini_sec):
    (mini_sec / MINI_ACCESSION / "index.json").write_text('{"directory": {"item": []}}')
    receipt = collect_company(context_mini, ticker="MINI")

    page = read_gap_sources(context_mini, ticker="MINI", group="breakdowns")
    result = declare_no_breakdown(context_mini, ticker="MINI", name="segments")

    assert receipt.skipped_filings == [MINI_ACCESSION]
    assert page["unavailable"] and not page["rows"]
    assert not result.accepted and not declared(context_mini)
    assert "segments" in missing_breakdowns(context_mini)


def test_total_revenue_alone_needs_no_split_and_new_evidence_reopens_only_the_affected_gap(context_mini, mini_sec):
    path = mini_sec / MINI_ACCESSION / "mini-20251231_htm.xml"
    original = path.read_text()
    path.write_text("".join(line for line in original.splitlines(keepends=True)
                            if 'contextRef="d-2025-' not in line))

    collect_company(context_mini, ticker="MINI")
    page = read_gap_sources(context_mini, ticker="MINI", group="breakdowns")

    with pytest.raises(ValueError, match="not separately disclosed"):
        read_table(context_mini, company="MINI", table="revenue_by_product")
    assert page["revenue"] == 1000 and not page["rows"]
    assert page["not_separately_disclosed"] == ["channels", "products", "regions", "segments"]
    assert missing_breakdowns(context_mini) == []

    path.write_text(original.replace(">700<", ">600<"))
    collect_company(context_mini, ticker="MINI")
    refused = declare_no_breakdown(context_mini, ticker="MINI", name="segments")

    assert missing_breakdowns(context_mini) == ["segments"]
    assert not refused.accepted
    path.write_text(original)
    receipt = collect_company(context_mini, ticker="MINI")
    assert receipt.chosen_breakdowns == ["segments"] and not missing_breakdowns(context_mini)


def test_one_category_covering_all_revenue_is_not_a_breakdown(context_mini, mini_sec):
    path = mini_sec / MINI_ACCESSION / "mini-20251231_htm.xml"
    path.write_text("".join(line for line in path.read_text().splitlines(keepends=True)
                            if 'contextRef="d-2025-south"' not in line).replace(">700<", ">1000<"))
    collect_company(context_mini, ticker="MINI")

    result = propose_breakdown(context_mini, ticker="MINI", name="segments", members=NORTH_SOUTH[:1],
                               fiscal_year_from=2025)

    assert not result.accepted
    assert not missing_breakdowns(context_mini)
    assert not context_mini.read_store().breakdown_figures("MINI")


def test_unknown_revenue_dimensions_prevent_false_absence(context_mini, mini_sec):
    path = mini_sec / MINI_ACCESSION / "mini-20251231_htm.xml"
    path.write_text(path.read_text().replace("us-gaap:StatementBusinessSegmentsAxis", "mini:DivisionAxis"))
    collect_company(context_mini, ticker="MINI")

    result = declare_no_breakdown(context_mini, ticker="MINI", name="segments")

    assert not result.accepted
    assert not declared(context_mini)
    assert "segments" in missing_breakdowns(context_mini)
