import copy
import json
from contextlib import closing

import pytest

from support.mini_company import MINI_ACCESSION
from solidus.kernel.records import LineItemMapping, NotReportedDeclaration
from solidus.collection.usecases.collect_company import collect_company
from solidus.collection.usecases.declarations import DeclarationResult, declare_not_reported
from solidus.collection.usecases.mappings import propose_mapping
from solidus.collection.usecases.derivation import save_mapping

OPERATING_INCOME_FORMULA = "us-gaap:GrossProfit - us-gaap:SellingGeneralAndAdministrativeExpense"
NOT_REPORTED_DETAIL = "declared not reported; no row of the fiscal {} income statement carries one of its known tags"


def values_of(context, line_item):
    with closing(context.read_store()) as store:
        return [value for value in store.line_item_values("MINI") if value.line_item == line_item]


def annual_rows(context, line_item):
    return {value.fiscal_year: (value.status, value.value, value.detail)
            for value in values_of(context, line_item) if value.period_type == "FY"}


def quarter_rows(context, line_item):
    return [value for value in values_of(context, line_item) if value.period_type != "FY"]


def declare(context, line_item, fiscal_year_from=None, fiscal_year_to=None):
    return declare_not_reported(context, ticker="MINI", line_item=line_item,
                                fiscal_year_from=fiscal_year_from, fiscal_year_to=fiscal_year_to)


def add_research_costs(mini_sec):
    path = mini_sec / "company_facts.json"
    payload = json.loads(path.read_text())
    entries = copy.deepcopy(payload["facts"]["us-gaap"]["SellingGeneralAndAdministrativeExpense"]["units"]["USD"])
    for entry in entries:
        entry["val"] = 30
    payload["facts"]["us-gaap"]["ResearchAndDevelopmentExpense"] = {
        "label": "ResearchAndDevelopmentExpense", "units": {"USD": entries}}
    path.write_text(json.dumps(payload))


def test_an_accepted_declaration_is_stored_and_lists_the_years(collected_mini):
    result = declare(collected_mini, "research_development")
    assert result == DeclarationResult(True, [], [2024, 2025])
    assert result.to_dict() == {"accepted": True, "reasons": [], "fiscal_years": [2024, 2025]}
    assert collected_mini.store().declarations("MINI") == [
        NotReportedDeclaration("research_development", None, None)]
    assert annual_rows(collected_mini, "research_development") == {
        2024: ("not_reported", None, NOT_REPORTED_DETAIL.format(2024)),
        2025: ("not_reported", None, NOT_REPORTED_DETAIL.format(2025)),
    }


def test_a_later_collection_applies_the_declaration_with_no_agent(collected_mini):
    declare(collected_mini, "research_development", fiscal_year_from=2025)
    receipt = collect_company(collected_mini, ticker="MINI")
    assert annual_rows(collected_mini, "research_development") == {
        2024: ("unmapped", None, "no source found"),
        2025: ("not_reported", None, NOT_REPORTED_DETAIL.format(2025)),
    }
    assert quarter_rows(collected_mini, "research_development") == []
    [status] = [line for line in receipt.line_items if line.name == "research_development"]
    assert status.status == "unmapped"


def test_a_later_collection_that_finds_a_source_ignores_the_declaration(collected_mini, mini_sec):
    declare(collected_mini, "research_development")
    add_research_costs(mini_sec)
    collect_company(collected_mini, ticker="MINI")
    assert {year: row[:2] for year, row in annual_rows(collected_mini, "research_development").items()} == {
        2024: ("resolved", 30.0), 2025: ("resolved", 30.0)}
    assert collected_mini.store().declarations("MINI") == [
        NotReportedDeclaration("research_development", None, None)]


def test_a_matching_filed_label_blocks_both_saved_and_new_declarations(collected_mini, mini_sec):
    assert declare(collected_mini, "research_development").accepted
    for path in (mini_sec / MINI_ACCESSION).glob("*_lab.xml"):
        path.write_text(path.read_text().replace("Gross profit", "Research and development")
                        .replace("Total Research and development", "Research and development"))

    collect_company(collected_mini, ticker="MINI")
    refused = declare(collected_mini, "research_development", fiscal_year_from=2025)

    assert annual_rows(collected_mini, "research_development")[2025][0] == "unmapped"
    assert not refused.accepted and "needs review" in refused.reasons[0]


def test_a_balance_sheet_line_item_cannot_be_declared(collected_mini):
    assert declare(collected_mini, "short_term_investments") == DeclarationResult(False, [
        "short_term_investments is a balance-sheet line item; the service marks it not reported itself once "
        "every balance-sheet line is assigned"], [])


@pytest.mark.parametrize("total", ["total_assets", "total_current_liabilities", "total_liabilities_and_equity"])
def test_a_balance_sheet_total_cannot_be_declared_and_is_sent_to_a_mapping(collected_mini, total):
    assert declare(collected_mini, total) == DeclarationResult(False, [
        f"{total} is a balance-sheet total; propose a mapping for it instead"], [])


def test_a_range_containing_a_year_with_a_source_is_rejected(collected_mini):
    propose_mapping(collected_mini, ticker="MINI", line_item="operating_income",
                    expression=OPERATING_INCOME_FORMULA, fiscal_year_from=2025)
    assert declare(collected_mini, "operating_income") == DeclarationResult(False, [
        "operating_income has a source in 2025; narrow the year range"], [])
    assert collected_mini.store().declarations("MINI") == []


def test_a_range_covering_no_collected_year_is_rejected(collected_mini):
    assert declare(collected_mini, "research_development", fiscal_year_from=2030) == DeclarationResult(
        False, ["the year range covers no collected fiscal year"], [])


def test_a_rejected_declaration_writes_nothing(collected_mini):
    before = collected_mini.store().line_item_values("MINI")
    result = declare(collected_mini, "capex")
    assert result == DeclarationResult(False, [
        "capex stays unmapped in 2024, 2025: "
        "declared not reported, but fiscal 2025 has no filed cash_flow statement to check"], [])
    assert collected_mini.store().declarations("MINI") == []
    assert collected_mini.store().line_item_values("MINI") == before


def test_a_declaration_against_a_known_tag_on_the_statement_is_rejected(collected_mini):
    save_mapping(collected_mini.store(), "MINI", LineItemMapping(
        "nonoperating_income", "us-gaap:InterestIncomeExpenseNonoperatingNet", 2030, None, "agent"))
    assert declare(collected_mini, "nonoperating_income").reasons == [
        "nonoperating_income stays unmapped in 2024, 2025: declared not reported, but the filed income statement "
        "has a row tagged us-gaap:InterestIncomeExpenseNonoperatingNet"]


@pytest.mark.parametrize("ticker, line_item, years, reason", [
    ("NOT A TICKER", "research_development", (None, None), "NOT A TICKER is not a valid ticker symbol"),
    ("MINI", "research_spending", (None, None), "research_spending is not a line item"),
    ("MINI", "research_development", (2025, 2024), "fiscal_year_from is after fiscal_year_to"),
    ("MINI", "shares_outstanding", (None, None),
     "shares_outstanding comes from the filing cover page and cannot be declared"),
])
def test_a_malformed_declaration_is_rejected_with_its_reason(collected_mini, ticker, line_item, years, reason):
    result = declare_not_reported(collected_mini, ticker=ticker, line_item=line_item,
                                  fiscal_year_from=years[0], fiscal_year_to=years[1])
    assert not result.accepted and result.reasons[0].startswith(reason) and result.fiscal_years == []
