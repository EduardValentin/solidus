from datetime import date

from research_data.aggregate.filed_statements import (
    AnnualReportStatement, FiledStatements, annual_report_statement, build_filed_statements,
)
from research_data.domain.records import Filing, FiledRow, InstanceFact, Period, PresentationRow, StatementRef


def test_statements_are_classified_by_their_root(mini):
    assert set(mini.rows) == {"income", "balance"}


def test_rows_carry_one_value_per_reported_period(mini):
    revenue = [r for r in mini.rows["income"] if r.concept == "us-gaap:Revenues"]
    assert {(r.period.end.year, r.value) for r in revenue} == {(2025, 1000.0), (2024, 500.0)}


def test_rows_carry_the_unit_of_their_fact(mini):
    assert {r.unit for r in mini.rows["income"] if r.concept == "us-gaap:Revenues"} == {"USD"}


def test_totals_and_leaves_come_from_the_calculation_file(mini):
    assert mini.leaves["balance"] == frozenset({
        "us-gaap:CashAndCashEquivalentsAtCarryingValue", "mini:TreasuryBillsCurrent",
        "us-gaap:AccountsReceivableNetCurrent", "us-gaap:PropertyPlantAndEquipmentNet",
        "us-gaap:AccountsPayableCurrent", "us-gaap:LongTermDebtCurrent",
        "us-gaap:LongTermDebtNoncurrent", "us-gaap:StockholdersEquity"})
    total = next(r for r in mini.rows["balance"] if r.concept == "us-gaap:Assets")
    assert total.is_total


def test_without_a_calculation_file_leaves_are_unknown(mini_inputs):
    statements = build_filed_statements(**{**mini_inputs, "calculation": []})
    assert statements.has_calculation is False and statements.leaves == {}


def test_classification_works_without_a_filing_summary(mini_inputs):
    statements = build_filed_statements(**{**mini_inputs, "statements": []})
    assert set(statements.rows) == {"income", "balance"}


def test_a_parenthetical_role_sharing_the_balance_sheet_root_is_ignored(mini_inputs):
    role = "http://example.com/role/BALANCESHEETSParenthetical"
    extra = [PresentationRow(role, 0, 0, "us-gaap:StatementOfFinancialPositionAbstract", "x")]
    extra += [PresentationRow(role, i + 1, 1, "us-gaap:Assets", "Assets") for i in range(30)]
    statements = build_filed_statements(**{**mini_inputs, "presentation": mini_inputs["presentation"] + extra})
    assert {r.label for r in statements.rows["balance"]}.isdisjoint({"x"})
    assert len(statements.rows["balance"]) == 24


def test_an_unrecognised_root_is_classified_through_its_name(mini_inputs):
    role = "http://example.com/role/CONSOLIDATEDSTATEMENTSOFCASHFLOWS"
    presentation = [
        PresentationRow(role, 0, 0, "mini:CustomAbstract", "Cash"),
        PresentationRow(role, 1, 1, "us-gaap:NetIncomeLoss", "Net income"),
    ]
    inputs = {**mini_inputs, "presentation": presentation,
              "statements": [StatementRef(role, "CONSOLIDATED STATEMENTS OF CASH FLOWS")]}
    assert set(build_filed_statements(**inputs).rows) == {"cash_flow"}


def test_an_unrecognised_root_without_a_summary_entry_is_not_a_statement(mini_inputs):
    role = "http://example.com/role/CONSOLIDATEDSTATEMENTSOFCASHFLOWS"
    presentation = [PresentationRow(role, 0, 0, "mini:CustomAbstract", "Cash"),
                    PresentationRow(role, 1, 1, "us-gaap:NetIncomeLoss", "Net income")]
    statements = build_filed_statements(**{**mini_inputs, "presentation": presentation, "statements": []})
    assert statements.rows == {}


def test_the_role_with_the_most_rows_wins(mini_inputs):
    role = "http://example.com/role/BALANCESHEETSALT"
    alt = [PresentationRow(role, 0, 0, "us-gaap:StatementOfFinancialPositionAbstract", "root"),
           PresentationRow(role, 1, 1, "us-gaap:Assets", "Assets")]
    statements = build_filed_statements(**{**mini_inputs, "presentation": alt + mini_inputs["presentation"]})
    assert len(statements.rows["balance"]) == 24
    assert "us-gaap:CashAndCashEquivalentsAtCarryingValue" in statements.concepts("balance")


def test_concepts_and_value_lookups(mini):
    assert "us-gaap:Assets" in mini.concepts("balance")
    assert mini.concepts("cash_flow") == frozenset()
    assert mini.value("balance", "us-gaap:Assets", date(2025, 12, 31)) == 1000.0
    assert mini.value("balance", "us-gaap:Assets", date(2023, 12, 31)) is None


def test_value_prefers_the_longest_duration_ending_on_the_date(mini_inputs):
    end = date(2025, 12, 31)
    short = InstanceFact("us-gaap:Revenues", "USD", Period(date(2025, 10, 1), end), 250.0, ())
    facts = mini_inputs["facts"] + [short]
    statements = build_filed_statements(**{**mini_inputs, "facts": facts})
    assert statements.value("income", "us-gaap:Revenues", end) == 1000.0


def test_abstract_rows_and_dimensional_facts_produce_no_rows(mini):
    assert all(r.concept != "us-gaap:IncomeStatementAbstract" for r in mini.rows["income"])
    revenue = [r for r in mini.rows["income"] if r.concept == "us-gaap:Revenues"]
    assert len(revenue) == 2


def test_ancestors_run_from_the_nearest_parent_to_the_root(mini):
    assert mini.ancestors("balance", "us-gaap:CashAndCashEquivalentsAtCarryingValue") == (
        "us-gaap:AssetsCurrent", "us-gaap:Assets")
    assert mini.ancestors("balance", "us-gaap:StockholdersEquity") == ("us-gaap:LiabilitiesAndStockholdersEquity",)


def test_ancestors_of_unknown_things_are_empty_and_cycles_terminate():
    cyclic = FiledStatements({}, {}, True, {"balance": {"a": "b", "b": "a"}})
    assert cyclic.ancestors("balance", "a") == ("b", "a")
    assert cyclic.ancestors("balance", "zzz") == ()
    assert cyclic.ancestors("income", "a") == ()
    assert FiledStatements({}, {}, False).parents == {}


def test_rows_carry_the_negated_flag(mini_inputs):
    presentation = [PresentationRow(r.role, r.position, r.depth, r.concept, r.label, r.concept == "us-gaap:CostOfRevenue")
                    for r in mini_inputs["presentation"]]
    statements = build_filed_statements(**{**mini_inputs, "presentation": presentation})
    flags = {r.concept: r.negated for r in statements.rows["income"]}
    assert flags["us-gaap:CostOfRevenue"] is True and flags["us-gaap:Revenues"] is False


NOTE_ROLE = "http://example.com/role/INCOMETAXESDetails"


def note_role_rows(count=40):
    rows = [PresentationRow(NOTE_ROLE, 0, 0, "mini:NoteAbstract", "Note")]
    return rows + [PresentationRow(NOTE_ROLE, i + 1, 1, "us-gaap:NetIncomeLoss", "Net income") for i in range(count)]


def test_a_root_classified_role_outranks_a_larger_name_classified_role(mini_inputs):
    statements = build_filed_statements(**{
        **mini_inputs,
        "presentation": mini_inputs["presentation"] + note_role_rows(),
        "statements": mini_inputs["statements"] + [StatementRef(NOTE_ROLE, "INCOME TAXES (Details)")],
    })
    assert "us-gaap:Revenues" in statements.concepts("income")
    assert len(statements.rows["income"]) == 16


def test_a_name_classified_role_is_used_when_no_root_role_exists(mini_inputs):
    presentation = [r for r in mini_inputs["presentation"] if "BALANCE" in r.role] + note_role_rows(3)
    statements = build_filed_statements(**{
        **mini_inputs, "presentation": presentation,
        "statements": [StatementRef(NOTE_ROLE, "INCOME TAXES (Details)")],
    })
    assert set(statements.rows) == {"balance", "income"}


def test_a_fact_repeated_in_several_contexts_gives_one_row(mini_inputs):
    repeated = [f for f in mini_inputs["facts"] if f.concept == "us-gaap:Revenues" and not f.dimensions]
    statements = build_filed_statements(**{**mini_inputs, "facts": mini_inputs["facts"] + repeated})
    assert len([r for r in statements.rows["income"] if r.concept == "us-gaap:Revenues"]) == 2


PERIOD_END = date(2026, 5, 31)


def filing(accession, form="10-K"):
    return Filing(accession, form, date(2026, 7, 20), PERIOD_END, "doc.htm", "")


def row(position, start=date(2025, 6, 1), label="Label"):
    return FiledRow("income", position, 0, f"mini:Concept{position}", label, False, Period(start, PERIOD_END), 1.0)


def test_the_statement_of_the_annual_report_is_its_accession_and_rows():
    rows = [row(1), row(2)]
    assert annual_report_statement([filing("acc-k")], {"acc-k": rows}) == AnnualReportStatement("acc-k", rows)


def test_a_statement_of_a_filing_that_is_not_an_annual_report_is_ignored():
    filings = [filing("acc-q", "10-Q"), filing("acc-a", "10-K/A")]
    assert annual_report_statement(filings, {"acc-q": [row(1)], "acc-a": [row(1)]}) is None


def test_a_filing_the_database_does_not_list_is_ignored():
    assert annual_report_statement([], {"acc-k": [row(1)]}) is None


def test_no_rows_give_no_statement():
    assert annual_report_statement([filing("acc-k")], {}) is None


def test_the_longest_period_wins_at_each_position():
    nine_months = row(1, date(2025, 9, 1), "nine months")
    year = row(1, date(2025, 6, 1), "year")
    assert annual_report_statement([filing("acc-k")], {"acc-k": [nine_months, year, row(2)]}) == AnnualReportStatement(
        "acc-k", [year, row(2)])


def test_an_instant_row_counts_as_the_shortest_period():
    instant = row(1, None, "instant")
    year = row(1, date(2025, 6, 1), "year")
    assert annual_report_statement([filing("acc-k")], {"acc-k": [instant, year]}) == AnnualReportStatement("acc-k", [year])


def test_equally_long_periods_keep_the_first_row_met_in_accession_order():
    later = row(1, label="later accession")
    earlier = row(1, label="earlier accession")
    filings = [filing("acc-a"), filing("acc-b")]
    assert annual_report_statement(filings, {"acc-b": [later], "acc-a": [earlier]}) == AnnualReportStatement("acc-a", [earlier])


def test_rows_come_back_in_position_order_and_the_accession_is_the_first_position_s():
    first = row(1, label="from b")
    second = row(2, label="from a")
    filings = [filing("acc-a"), filing("acc-b")]
    assert annual_report_statement(filings, {"acc-a": [second], "acc-b": [first]}) == AnnualReportStatement("acc-b", [first, second])
