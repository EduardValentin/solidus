import pytest

from solidus.research_items.ports.facade import SectionEntry
from solidus.research_items.usecases.facade import (
    ASKED_JUDGMENT_RENEWED_BY,
    JUDGMENT_WORD_LIMIT,
    section_entry,
    SECTIONS,
    STANDARD_JUDGMENTS,
)

EXPECTED_SECTIONS = [
    ("verdict", "Verdict", 900, "annual_report"),
    ("explain_simply", "The business in simple words", 200, "annual_report"),
    ("competitive_position", "What protects the business (moat)", 300, "annual_report"),
    ("business", "Business", 300, "annual_report"),
    ("customers", "Customers", 300, "annual_report"),
    ("competitors", "Competitors", 300, "annual_report"),
    ("strategy", "Strategy", 300, "annual_report"),
    ("risks", "Risks", 300, "annual_report"),
    ("management", "Management", 300, "annual_report"),
    ("capital_allocation", "Capital allocation", 300, "annual_report"),
    ("call_trends", "Trends across earnings calls", 300, "quarter"),
]
EXPECTED_JUDGMENTS = [
    ("income_statement", "Income statement", "annual_report", "income_statement"),
    ("balance_sheet", "Balance sheet", "annual_report", "balance_sheet"),
    ("cash_flow_statement", "Cash flow statement", "annual_report", "cash_flow"),
    ("debt_and_footnotes", "Debt and its footnotes", "annual_report", "balance_sheet"),
    ("accounting_choices", "Accounting choices", "annual_report", "income_statement"),
    ("cash_spent", "How cash was spent", "annual_report", "cash_spent"),
    ("working_capital_and_inventory", "Working capital and inventory", "quarter", "balance_sheet"),
    ("insider_transactions", "Insider transactions", "quarter", "insider_transactions"),
    ("guidance_against_results", "Guidance against results", "quarter", "quarterly_results"),
]


def test_every_section_key_and_standard_judgment_is_listed_once_in_order():
    assert [(e.key, e.title, e.word_limit, e.renewed_by) for e in SECTIONS] == EXPECTED_SECTIONS
    assert [e.position for e in SECTIONS] == list(range(1, 12))
    assert [(e.key, e.title, e.renewed_by, e.shown_with) for e in STANDARD_JUDGMENTS] == EXPECTED_JUDGMENTS
    assert [e.position for e in STANDARD_JUDGMENTS] == list(range(1, 10))
    assert (JUDGMENT_WORD_LIMIT, ASKED_JUDGMENT_RENEWED_BY) == (80, "quarter")


def test_a_fixed_key_finds_its_entry():
    assert section_entry("risks") == SECTIONS[7]


def test_a_call_section_is_named_for_its_quarter():
    assert section_entry("calls/FY2026Q1") == SectionEntry(
        "calls/FY2026Q1", "Earnings call FY2026Q1", 12, 400, "never")


@pytest.mark.parametrize("key", ["outlook", "calls/", "calls/2026Q1", "calls/FY2026Q5", "calls/FY2026Q1x", "Business"])
def test_any_other_key_has_no_entry(key):
    assert section_entry(key) is None
