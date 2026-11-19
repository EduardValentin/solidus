from pathlib import Path

from research_data.parse.annual_report import split_annual_report

FIXTURES = Path(__file__).parent.parent.parent / "fixtures"
TENK_SAMPLE = (FIXTURES / "documents" / "tenk_sample.html").read_bytes()


def test_sections_are_extracted_from_an_annual_report():
    sections = split_annual_report(TENK_SAMPLE)
    assert set(sections) == {"business", "risk_factors", "management_discussion"}
    assert "smartphones" in sections["business"].lower() and "iPhone" in sections["business"]
    assert "Macroeconomic" in sections["risk_factors"] and "Supply Chain" in sections["risk_factors"]
    assert "Total net sales" in sections["management_discussion"]


def test_the_financial_statements_item_ends_the_last_section():
    management_discussion = split_annual_report(TENK_SAMPLE)["management_discussion"]
    assert "Item 8" not in management_discussion
    assert "financial statements appear" not in management_discussion


def test_paragraphs_of_a_section_are_separated_by_a_blank_line():
    business = split_annual_report(TENK_SAMPLE)["business"]
    assert business.count("\n\n") == 1 and business.startswith("The Company designs")


def test_another_item_ends_the_section_before_it():
    html = (
        b"<div>ITEM 1A. RISK FACTORS</div><div>Widgets may fall out of fashion.</div>"
        b"<div>ITEM 1B. UNRESOLVED STAFF COMMENTS</div><div>None.</div>"
        b"<div>ITEM 7A. QUANTITATIVE AND QUALITATIVE DISCLOSURES ABOUT MARKET RISK</div><div>Rates matter.</div>"
    )
    assert split_annual_report(html) == {"risk_factors": "Widgets may fall out of fashion.",
                                         "market_risk": "Rates matter."}


def test_table_of_contents_rows_open_no_section():
    html = (
        b"<table><tr><td>Item 1.</td><td>Business</td><td>3</td></tr>"
        b"<tr><td>Item 1A.</td><td>Risk Factors</td><td>4</td></tr></table>"
        b"<div>Item 1. Business</div><div>We make widgets.</div>"
    )
    assert split_annual_report(html) == {"business": "We make widgets."}


def test_a_heading_without_text_is_not_a_section():
    html = b"<div>Item 1. Business</div><div>We make widgets.</div><div>Item 7A. Market Risk</div>"
    assert split_annual_report(html) == {"business": "We make widgets."}
