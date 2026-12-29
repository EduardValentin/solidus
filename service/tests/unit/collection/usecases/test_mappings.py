import json
from contextlib import closing

import pytest

from fakes import InMemoryStore
from support.mini_company import add_annual_report_for_2026, MINI_ACCESSION
from solidus.collection.ports.sources import SecUnavailable
from solidus.collection.usecases import mappings as mappings_usecase

from solidus.kernel.records import LineItemMapping
from solidus.sources.sec.parse.xbrl_linkbases import STANDARD_LABEL
from solidus.collection.usecases.collect_company import collect_company
from solidus.collection.usecases.mappings import MAPPABLE_LINE_ITEMS, ProposalResult, propose_mapping
from solidus.collection.usecases.read import read_data

OPERATING_INCOME_FORMULA = "us-gaap:GrossProfit - us-gaap:SellingGeneralAndAdministrativeExpense"
OPERATING_INCOME_LABELS = {"us-gaap:GrossProfit": "Gross profit",
                           "us-gaap:SellingGeneralAndAdministrativeExpense": "Selling and administrative expense"}


def annual_value(context, line_item, fiscal_year):
    with closing(context.read_store()) as store:
        [value] = [each for each in store.line_item_values("MINI", fiscal_year)
                   if each.line_item == line_item and each.period_type == "FY"]
    return value


def operating_income_status(context, fiscal_year):
    return annual_value(context, "operating_income", fiscal_year).status


def test_formula_for_an_unpresented_line_is_accepted_and_stored(collected_mini):
    result = propose_mapping(collected_mini, ticker="MINI", line_item="operating_income",
                             expression="us-gaap:GrossProfit - us-gaap:SellingGeneralAndAdministrativeExpense")
    assert result.accepted and result.values[2025] == 150.0
    assert operating_income_status(collected_mini, 2025) == "computed"


def test_a_formula_that_breaks_the_income_bridge_is_rejected(collected_mini_with_nonoperating):
    before = collected_mini_with_nonoperating.store().mappings("MINI")
    result = propose_mapping(collected_mini_with_nonoperating, ticker="MINI",
                             line_item="operating_income", expression="us-gaap:GrossProfit")
    assert not result.accepted and "income_bridge" in result.reasons[0]
    assert result.reasons == ["income_bridge fails in 2024, 2025: in 2025 pretax_income is 160, "
                              "but operating_income 400 + nonoperating_income 10 gives 410"]
    assert result.values == {}
    assert collected_mini_with_nonoperating.store().mappings("MINI") == before


def test_a_correct_formula_passes_the_income_bridge(collected_mini_with_nonoperating):
    result = propose_mapping(collected_mini_with_nonoperating, ticker="MINI",
                             line_item="operating_income", expression=OPERATING_INCOME_FORMULA)
    assert result == ProposalResult(True, [], {2024: 75.0, 2025: 150.0}, OPERATING_INCOME_LABELS)


def test_a_concept_from_outside_the_statement_is_rejected(collected_mini):
    result = propose_mapping(collected_mini, ticker="MINI", line_item="short_term_investments",
                             expression="us-gaap:Revenues")
    assert not result.accepted and "not on the balance statement" in result.reasons[0]
    assert result.reasons == ["us-gaap:Revenues is not on the balance statement in 2024, 2025"]


def test_assigning_the_unclaimed_line_clears_the_coverage_failure(collected_mini):
    propose_mapping(collected_mini, ticker="MINI", line_item="short_term_investments",
                    expression="mini:TreasuryBillsCurrent")
    coverage = read_data(collected_mini, table="checks", ticker="MINI",
                         filters={"name": "balance_sheet_coverage"})
    assert "mini:TreasuryBillsCurrent" not in coverage[0]["detail"]


def test_a_concept_already_used_by_another_balance_item_is_rejected(collected_mini):
    result = propose_mapping(collected_mini, ticker="MINI", line_item="other_assets",
                             expression="us-gaap:CashAndCashEquivalentsAtCarryingValue")
    assert not result.accepted and "already used by cash" in result.reasons[0]
    assert result.reasons == ["us-gaap:CashAndCashEquivalentsAtCarryingValue is already used by cash"]


@pytest.mark.parametrize("line_item, expression, years, reason", [
    ("operating_profit", "us-gaap:GrossProfit", (None, None), "operating_profit is not a line item"),
    ("operating_income", "us-gaap:GrossProfit * 2", (None, None), "the expression is not a signed sum of tags"),
    ("operating_income", "us-gaap:GrossProfit", (2025, 2024), "fiscal_year_from is after fiscal_year_to"),
    ("shares_outstanding", "dei:EntityCommonStockSharesOutstanding", (None, None),
     "shares_outstanding comes from the filing cover page and cannot be mapped"),
])
def test_a_malformed_proposal_is_rejected_with_one_reason(collected_mini, line_item, expression, years, reason):
    result = propose_mapping(collected_mini, ticker="MINI", line_item=line_item,
                             expression=expression, fiscal_year_from=years[0], fiscal_year_to=years[1])
    assert result == ProposalResult(False, [reason], {}, {})


def test_a_concept_without_an_annual_value_is_rejected(collected_mini):
    result = propose_mapping(collected_mini, ticker="MINI", line_item="operating_income",
                             expression="us-gaap:OperatingIncomeLoss")
    assert result.reasons[0] == "us-gaap:OperatingIncomeLoss has no annual value in 2024, 2025"


def test_a_rejected_proposal_leaves_the_mappings_and_values_unchanged(collected_mini):
    before = collected_mini.store().line_item_values("MINI")
    result = propose_mapping(collected_mini, ticker="MINI", line_item="short_term_investments",
                             expression="us-gaap:Revenues")
    assert not result.accepted
    assert collected_mini.store().mappings("MINI") == []
    assert collected_mini.store().line_item_values("MINI") == before


def test_an_accepted_proposal_is_stored_as_an_agent_mapping_and_survives_a_later_collection(collected_mini):
    propose_mapping(collected_mini, ticker="mini", line_item="operating_income",
                    expression=OPERATING_INCOME_FORMULA)
    collect_company(collected_mini, ticker="MINI")
    assert collected_mini.store().mappings("MINI") == [
        LineItemMapping("operating_income", OPERATING_INCOME_FORMULA, None, None, "agent")]
    assert operating_income_status(collected_mini, 2024) == operating_income_status(collected_mini, 2025) == "computed"


def test_a_mapping_limited_to_a_year_range_leaves_other_years_unmapped(collected_mini):
    result = propose_mapping(collected_mini, ticker="MINI", line_item="operating_income",
                             expression=OPERATING_INCOME_FORMULA, fiscal_year_from=2025, fiscal_year_to=2025)
    assert result == ProposalResult(True, [], {2025: 150.0}, OPERATING_INCOME_LABELS)
    assert operating_income_status(collected_mini, 2025) == "computed"
    assert operating_income_status(collected_mini, 2024) == "unmapped"


def test_a_notes_item_may_use_a_concept_off_its_statement(collected_mini):
    result = propose_mapping(collected_mini, ticker="MINI", line_item="interest_expense",
                             expression="us-gaap:LongTermDebtCurrent")
    assert result == ProposalResult(True, [], {2024: 25.0, 2025: 50.0},
                                    {"us-gaap:LongTermDebtCurrent": "Current portion of long-term debt"})


def test_a_value_that_disagrees_with_the_filed_statement_is_rejected(context_mini, mini_sec):
    path = mini_sec / "company_facts.json"
    payload = json.loads(path.read_text())
    for entry in payload["facts"]["mini"]["TreasuryBillsCurrent"]["units"]["USD"]:
        if entry["end"] == "2025-12-31":
            entry["val"] = 201
    path.write_text(json.dumps(payload))
    collect_company(context_mini, ticker="MINI")
    result = propose_mapping(context_mini, ticker="MINI", line_item="short_term_investments",
                             expression="mini:TreasuryBillsCurrent")
    assert result.reasons == ["short_term_investments disagrees with the filed statement in 2025: "
                              "in 2025 mini:TreasuryBillsCurrent is 201 in company facts and 200 in the filing"]


def test_a_company_that_cannot_be_derived_gives_one_reason(collected_mini):
    result = propose_mapping(collected_mini, ticker="NOPE", line_item="operating_income",
                             expression=OPERATING_INCOME_FORMULA)
    assert result == ProposalResult(False, ["NOPE is not a ticker the SEC lists"], {}, {})


def test_a_year_range_outside_the_collected_years_is_rejected(collected_mini):
    result = propose_mapping(collected_mini, ticker="MINI", line_item="operating_income",
                             expression=OPERATING_INCOME_FORMULA, fiscal_year_from=2030)
    assert result == ProposalResult(False, ["the year range covers no collected fiscal year"], {},
                                    OPERATING_INCOME_LABELS)
    assert collected_mini.store().mappings("MINI") == []


def test_a_year_limited_proposal_keeps_the_saved_mapping_for_its_other_years(collected_mini):
    propose_mapping(collected_mini, ticker="MINI", line_item="operating_income",
                    expression=OPERATING_INCOME_FORMULA)
    result = propose_mapping(collected_mini, ticker="MINI", line_item="operating_income",
                             expression=OPERATING_INCOME_FORMULA, fiscal_year_from=2025)
    assert result == ProposalResult(True, [], {2025: 150.0}, OPERATING_INCOME_LABELS)
    assert collected_mini.store().mappings("MINI") == [
        LineItemMapping("operating_income", OPERATING_INCOME_FORMULA, None, 2024, "agent"),
        LineItemMapping("operating_income", OPERATING_INCOME_FORMULA, 2025, None, "agent"),
    ]
    assert operating_income_status(collected_mini, 2024) == operating_income_status(collected_mini, 2025) == "computed"


def test_an_accepted_proposal_is_written_from_its_one_derivation(collected_mini, monkeypatch):
    real_derive = mappings_usecase.derive_company

    def offline(folder, name):
        raise SecUnavailable(503, name)

    def derive_then_go_offline(*args, **kwargs):
        derived = real_derive(*args, **kwargs)
        monkeypatch.setattr(collected_mini.sec, "_read", offline)
        return derived

    monkeypatch.setattr(mappings_usecase, "derive_company", derive_then_go_offline)
    result = propose_mapping(collected_mini, ticker="MINI", line_item="operating_income",
                             expression=OPERATING_INCOME_FORMULA)
    assert result.accepted
    assert operating_income_status(collected_mini, 2025) == "computed"


def test_a_failed_write_saves_nothing_and_says_why(collected_mini, monkeypatch):
    before = collected_mini.store().line_item_values("MINI")

    def broken(self, ticker, values):
        raise RuntimeError("disk full")

    monkeypatch.setattr(InMemoryStore, "replace_values", broken)
    result = propose_mapping(collected_mini, ticker="MINI", line_item="operating_income",
                             expression=OPERATING_INCOME_FORMULA)
    assert result == ProposalResult(False, ["could not store the mapping: RuntimeError: disk full"], {},
                                    OPERATING_INCOME_LABELS)
    assert collected_mini.store().mappings("MINI") == []
    assert collected_mini.store().line_item_values("MINI") == before


def test_a_proposal_result_reads_as_a_dictionary_keyed_by_fiscal_year_text():
    result = ProposalResult(True, [], {2024: 75.0, 2025: 150.0}, {"us-gaap:GrossProfit": "Gross profit"})
    assert result.to_dict() == {"accepted": True, "reasons": [], "values": {"2024": 75.0, "2025": 150.0},
                                "labels": {"us-gaap:GrossProfit": "Gross profit"}}


def test_cover_page_items_are_not_mappable():
    assert "shares_outstanding" not in MAPPABLE_LINE_ITEMS and "revenue" in MAPPABLE_LINE_ITEMS


TOTAL_LIABILITIES_FORMULA = "us-gaap:LiabilitiesAndStockholdersEquity - us-gaap:StockholdersEquity"


def test_total_liabilities_can_still_be_mapped_as_total_less_equity(collected_mini):
    result = propose_mapping(collected_mini, ticker="MINI", line_item="total_liabilities",
                             expression=TOTAL_LIABILITIES_FORMULA)
    assert result.accepted and result.values == {2024: 250.0, 2025: 500.0}
    assert result.labels == {"us-gaap:LiabilitiesAndStockholdersEquity": "Total liabilities and shareholders' equity",
                             "us-gaap:StockholdersEquity": "Total shareholders' equity"}
    value = annual_value(collected_mini, "total_liabilities", 2025)
    assert (value.value, value.status) == (500.0, "computed")


def test_a_rejected_proposal_shows_the_wording_of_each_tag_or_nothing_off_the_statements(collected_mini):
    on_income = propose_mapping(collected_mini, ticker="MINI", line_item="short_term_investments",
                                expression="us-gaap:Revenues")
    assert not on_income.accepted and on_income.labels == {"us-gaap:Revenues": "Revenues"}
    nowhere = propose_mapping(collected_mini, ticker="MINI", line_item="operating_income",
                              expression="us-gaap:OperatingIncomeLoss")
    assert not nowhere.accepted and nowhere.labels == {"us-gaap:OperatingIncomeLoss": ""}


def test_a_proposal_refused_before_derivation_has_no_labels(collected_mini):
    result = propose_mapping(collected_mini, ticker="NOPE", line_item="operating_income",
                             expression=OPERATING_INCOME_FORMULA)
    assert result.labels == {}


OWN_TAG_DETAIL = ("mini:TreasuryBillsCurrent is not in the SEC's company facts; its amount comes from the filed "
                  "statement")


def test_a_proposal_using_a_companys_own_tag_is_accepted(collected_mini_without_own_tag_facts):
    context = collected_mini_without_own_tag_facts
    result = propose_mapping(context, ticker="MINI", line_item="short_term_investments",
                             expression="mini:TreasuryBillsCurrent")
    assert result == ProposalResult(True, [], {2024: 100.0, 2025: 200.0},
                                    {"mini:TreasuryBillsCurrent": "Treasury bills"})
    value = annual_value(context, "short_term_investments", 2025)
    assert (value.status, value.detail) == ("resolved", f"stored mapping; {OWN_TAG_DETAIL}")


def test_a_proposal_using_an_own_tag_absent_from_the_statement_is_rejected(collected_mini_without_own_tag_facts):
    result = propose_mapping(collected_mini_without_own_tag_facts, ticker="MINI",
                             line_item="operating_income", expression="mini:TreasuryBillsCurrent")
    assert not result.accepted
    assert result.reasons == ["mini:TreasuryBillsCurrent is not on the income statement in 2024, 2025"]


def _second_issuer(collected_mini, mini_sec, target_label, cash):
    context = collected_mini
    proposal = propose_mapping(context, ticker="MINI", line_item="short_term_investments",
                               expression="mini:TreasuryBillsCurrent")
    (mini_sec / "company_tickers.json").write_text(json.dumps({
        "0": {"cik_str": 3, "ticker": "OTHER", "title": "Other Corp"}}))
    submissions = mini_sec / "submissions.json"
    submissions.write_text(json.dumps({**json.loads(submissions.read_text()), "cik": "0000000003"}))
    for path in (mini_sec / MINI_ACCESSION).glob("*.xml"):
        path.write_text(path.read_text().replace("mini:", "other:").replace("xmlns:mini=", "xmlns:other=")
                        .replace("mini_TreasuryBillsCurrent", "other_TreasuryBillsCurrent")
                        .replace(">300</us-gaap:CashAnd", f">{cash}</us-gaap:CashAnd")
                        .replace("Treasury bills", target_label).replace(">200</other:Treasury", ">312</other:Treasury"))
    facts = mini_sec / "company_facts.json"
    data = json.loads(facts.read_text())
    data["facts"]["us-gaap"]["CashAndCashEquivalentsAtCarryingValue"]["units"]["USD"][0]["val"] = cash
    del data["facts"]["mini"]
    facts.write_text(json.dumps(data))

    assert proposal.accepted
    return context


def test_a_matching_extension_name_in_another_filing_cannot_reuse_an_agent_mapping(collected_mini, mini_sec):
    context = _second_issuer(collected_mini, mini_sec, "Treasury bills", 188)

    receipt = collect_company(context, ticker="OTHER")

    assert receipt.status != "failed"
    with closing(context.read_store()) as store:
        [row] = [v for v in store.line_item_values("OTHER", 2025)
                 if v.line_item == "short_term_investments" and v.period_type == "FY"]
        assert row.value is None
        assert store.mappings("OTHER") == []


def test_direct_proposals_cannot_override_a_contradictory_current_asset_calculation(collected_mini, mini_sec):
    context = _second_issuer(collected_mini, mini_sec, "Treasury bills", 300)
    collect_company(context, ticker="OTHER")

    refused = propose_mapping(context, ticker="OTHER", line_item="short_term_investments",
                              expression="other:TreasuryBillsCurrent", fiscal_year_from=2025)

    assert not refused.accepted and "contradicts its filed calculation" in refused.reasons[0]
    with closing(context.read_store()) as store:
        assert store.mappings("OTHER") == []


def _approve_custom_note(context_mini, mini_sec):
    folder = mini_sec / MINI_ACCESSION
    summary = folder / "FilingSummary.xml"
    summary.write_text(summary.read_text().replace("</MyReports>", """
        <Report><Role>leases</Role><ShortName>Lease detail</ShortName>
        <MenuCategory>Details</MenuCategory></Report></MyReports>"""))
    presentation = folder / "mini-20251231_pre.xml"
    presentation.write_text(presentation.read_text().replace("</link:linkbase>", """
        <link:presentationLink xlink:role="leases">
          <link:loc xlink:label="root" xlink:href="#mini_LeaseAbstract"/>
          <link:loc xlink:label="asset" xlink:href="#mini_LeaseAsset"/>
          <link:presentationArc xlink:from="root" xlink:to="asset" order="1"/>
        </link:presentationLink></link:linkbase>"""))
    labels = folder / "mini-20251231_lab.xml"
    labels.write_text(labels.read_text().replace("</link:labelLink>", f"""
        <link:loc xlink:label="asset" xlink:href="#mini_LeaseAsset"/>
        <link:label xlink:label="lease" xlink:role="{STANDARD_LABEL}" xml:lang="en-US">Operating lease right-of-use assets</link:label>
        <link:labelArc xlink:from="asset" xlink:to="lease"/></link:labelLink>"""))
    instance = folder / "mini-20251231_htm.xml"
    instance.write_text(instance.read_text().replace("</xbrl>", """
        <mini:LeaseAsset contextRef="i-2025" unitRef="usd">61</mini:LeaseAsset></xbrl>"""))
    item = "operating_lease_assets"
    collect_company(context_mini, ticker="MINI")
    rows = read_data(context_mini, table="filed_statement", ticker="MINI", filters={"statement": "note"})
    assert [r["concept"] for r in rows] == ["mini:LeaseAsset"]

    proposal = propose_mapping(context_mini, ticker="MINI", line_item=item,
                               expression="mini:LeaseAsset", fiscal_year_from=2025, fiscal_year_to=2025)

    assert proposal.accepted and proposal.values == {2025: 61}
    return presentation, labels, instance


def test_a_company_note_rule_uses_the_new_amount_and_stays_annual(context_mini, mini_sec):
    _approve_custom_note(context_mini, mini_sec)
    folder = add_annual_report_for_2026(mini_sec)
    path = folder / "mini-20251231_htm.xml"
    path.write_text(path.read_text().replace(">61<", ">94<"))

    receipt = collect_company(context_mini, ticker="MINI")

    assert receipt.reason is None
    item = "operating_lease_assets"
    assert annual_value(context_mini, item, 2026).value == 94
    with closing(context_mini.read_store()) as store:
        assert [m.origin for m in store.mappings("MINI")] == ["agent_note", "company_note"]
        assert not store.mapping_examples("OTHER")
        assert not any(v.value is not None for v in store.line_item_values("MINI")
                       if v.line_item == item and v.period_type != "FY")


def test_close_gaps_keeps_a_custom_note_source_with_its_issuer(context_mini, mini_sec):
    presentation, labels, instance = _approve_custom_note(context_mini, mini_sec)
    item = "operating_lease_assets"
    context = _second_issuer(context_mini, mini_sec, "Treasury bills", 188)
    for path in (presentation, labels, instance):
        path.write_text(path.read_text().replace("mini_Lease", "other_Lease").replace(">61<", ">94<"))

    def collect_other():
        assert collect_company(context, ticker="OTHER").status != "failed"
        with closing(context.read_store()) as store:
            assert store.mappings("OTHER") == []
            return next(v.value for v in store.line_item_values("OTHER", 2025)
                        if v.line_item == item and v.period_type == "FY")

    assert collect_other() is None
    with closing(context.store()) as store:
        store.replace_mappings("MINI", item, [])
    assert collect_other() is None
