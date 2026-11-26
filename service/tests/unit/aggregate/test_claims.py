from datetime import date

from research_data.aggregate.claims import assigned_line_item
from research_data.domain.records import LineItemValue


def claim(line_item, expression, status="resolved", year=2025):
    return LineItemValue(line_item, "FY", year, None, date(year, 12, 31), 1.0, status, expression, "")


def assigned(values, concept="us-gaap:Cash", statement="balance", ancestors=()):
    return assigned_line_item(values, fiscal_year=2025, statement=statement, concept=concept, ancestors=ancestors)


def test_a_row_counts_toward_the_line_item_whose_expression_names_it():
    assert assigned([claim("cash", "us-gaap:Cash")]) == "cash"


def test_a_row_no_expression_names_counts_toward_nothing():
    assert assigned([claim("cash", "us-gaap:Other")]) is None


def test_a_single_tag_claim_beats_a_sum_naming_the_same_row():
    values = [claim("short_term_investments", "us-gaap:Cash + us-gaap:Bills"), claim("cash", "us-gaap:Cash")]
    assert assigned(values) == "cash"


def test_among_equal_claims_the_line_item_listed_first_in_the_registry_wins():
    values = [claim("other_assets", "us-gaap:Cash"), claim("cash", "us-gaap:Cash")]
    assert assigned(values) == "cash"


def test_a_direct_claim_beats_a_balance_sheet_claim_made_through_an_ancestor():
    values = [claim("book_equity", "us-gaap:Equity"), claim("other_equity", "us-gaap:Retained")]
    assert assigned(values, concept="us-gaap:Retained", ancestors=("us-gaap:Equity",)) == "other_equity"


def test_a_balance_sheet_claim_through_an_ancestor_counts_when_no_claim_is_direct():
    values = [claim("book_equity", "us-gaap:Equity")]
    assert assigned(values, concept="us-gaap:Retained", ancestors=("us-gaap:Equity",)) == "book_equity"


def test_claims_of_other_years_and_failed_values_are_ignored():
    values = [claim("cash", "us-gaap:Cash", year=2024), claim("cash", "us-gaap:Cash", status="mismatch")]
    assert assigned(values) is None
