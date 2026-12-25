import re

from solidus.research_items.ports.facade import JudgmentEntry, RenewedBy, SectionEntry

JUDGMENT_WORD_LIMIT = 80
ASKED_JUDGMENT_RENEWED_BY: RenewedBy = "quarter"
CALL_KEY = re.compile(r"calls/(FY\d{4}Q[1-4])")
CALL_WORD_LIMIT = 400


def _sections(*rows: tuple[str, str, int, RenewedBy]) -> tuple[SectionEntry, ...]:
    return tuple(SectionEntry(key, title, position, word_limit, renewed_by)
                 for position, (key, title, word_limit, renewed_by) in enumerate(rows, start=1))


def _judgments(*rows: tuple[str, str, RenewedBy, str]) -> tuple[JudgmentEntry, ...]:
    return tuple(JudgmentEntry(key, title, position, renewed_by, shown_with)
                 for position, (key, title, renewed_by, shown_with) in enumerate(rows, start=1))


SECTIONS = _sections(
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
)

STANDARD_JUDGMENTS = _judgments(
    ("income_statement", "Income statement", "annual_report", "income_statement"),
    ("balance_sheet", "Balance sheet", "annual_report", "balance_sheet"),
    ("cash_flow_statement", "Cash flow statement", "annual_report", "cash_flow"),
    ("debt_and_footnotes", "Debt and its footnotes", "annual_report", "balance_sheet"),
    ("accounting_choices", "Accounting choices", "annual_report", "income_statement"),
    ("cash_spent", "How cash was spent", "annual_report", "cash_spent"),
    ("working_capital_and_inventory", "Working capital and inventory", "quarter", "balance_sheet"),
    ("insider_transactions", "Insider transactions", "quarter", "insider_transactions"),
    ("guidance_against_results", "Guidance against results", "quarter", "quarterly_results"),
)


def section_entry(key: str) -> SectionEntry | None:
    call = CALL_KEY.fullmatch(key)
    if call:
        return SectionEntry(key, f"Earnings call {call[1]}", len(SECTIONS) + 1, CALL_WORD_LIMIT, "never")
    return next((entry for entry in SECTIONS if entry.key == key), None)
