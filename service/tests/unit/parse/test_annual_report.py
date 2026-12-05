from pathlib import Path

import pytest

from solidus.sources.sec.parse.annual_report import split_annual_report

FIXTURES = Path(__file__).parent.parent.parent / "fixtures"
TENK_SAMPLE = (FIXTURES / "documents" / "tenk_sample.html").read_bytes()


def test_sections_are_extracted_from_an_annual_report():
    sections = split_annual_report(TENK_SAMPLE)
    assert set(sections) == {"business", "risk_factors", "management_discussion", "notes"}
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


def test_the_notes_run_from_their_heading_to_the_next_item():
    notes = split_annual_report(TENK_SAMPLE)["notes"]
    assert notes.startswith("Note 1 - Summary of Significant Accounting Policies")
    assert "Revenue is recognized when control transfers." in notes and "Services net sales grew." in notes
    assert "Notes to Consolidated Financial Statements" not in notes
    assert "Item 9" not in notes and "None." not in notes


def _notes_body(label):
    return f"{label} " + " ".join(["policy"] * 200)


def _divs(*paragraphs):
    return "".join(f"<div>{p}</div>" for p in paragraphs).encode()


def test_a_table_of_contents_line_does_not_start_the_notes():
    html = _divs("Notes to Consolidated Financial Statements", "F-7", "Item 9. Changes in and Disagreements",
                 "None.", "Item 1. Business", "We make widgets.")
    assert split_annual_report(html) == {"business": "We make widgets."}


def test_an_index_entry_followed_by_statements_leaves_no_notes():
    html = _divs("Item 15. Exhibits", "See the index.", "SIGNATURES", "Signed.",
                 "Notes to Consolidated Financial Statements", "F-7",
                 "Report of Independent Auditors", "CONSOLIDATED BALANCE SHEETS", "Cash 5", "Note 1.")
    assert "notes" not in split_annual_report(html)


def test_notes_that_follow_the_signatures_page_reference_are_found_after_item_15():
    body = _notes_body("Note 1 - Basis.")
    html = _divs("Item 8. Financial Statements and Supplementary Data", "See page F-1.",
                 "Item 15. Exhibits and Financial Statement Schedules", "See the index.",
                 "SIGNATURES", "Pursuant to the requirements, the registrant has signed.",
                 "Notes to the Condensed Consolidated Financial Statements", body, "SIGNATURES", "Signed.")
    assert split_annual_report(html) == {"notes": body}


def test_a_run_from_an_index_entry_through_the_statements_into_the_notes_is_kept_whole():
    body = _notes_body("Note 1 - Basis.")
    html = _divs("Notes to Consolidated Financial Statements", "F-7", "Report of Independent Auditors",
                 "CONSOLIDATED BALANCE SHEETS", "Cash 5", "Notes to Consolidated Financial Statements", body)
    assert split_annual_report(html) == {
        "notes": "\n\n".join(["F-7", "Report of Independent Auditors", "CONSOLIDATED BALANCE SHEETS", "Cash 5", body])}


def test_a_table_of_contents_entry_loses_to_the_real_notes():
    body = _notes_body("Note 1 - Basis.")
    html = _divs("Notes to Consolidated Financial Statements", "F-7", "Item 9. Changes in and Disagreements",
                 "Item 8. Financial Statements", "Notes to Consolidated Financial Statements", body,
                 "Item 9. Changes in and Disagreements", "None.")
    assert split_annual_report(html) == {"notes": body}


def test_the_notes_are_the_longest_run_not_a_later_exhibit_list():
    notes = " ".join(["policy"] * 400)
    exhibits = " ".join(["exhibit"] * 300)
    html = _divs("Item 8. Financial Statements", "Notes to Consolidated Financial Statements", notes,
                 "Item 9. Changes in and Disagreements", "None.", "Item 15. Exhibits",
                 "Notes to Consolidated Financial Statements", exhibits)
    assert split_annual_report(html) == {"notes": notes}


def test_a_page_header_repeated_without_a_continued_mark_does_not_split_the_notes():
    pages = [_notes_body(f"Note {number} - Policy.") for number in (1, 2, 3)]
    html = _divs(*(part for page in pages for part in ("Notes to Consolidated Financial Statements", page)),
                 "Item 9. Changes")
    assert split_annual_report(html) == {"notes": "\n\n".join(pages)}


@pytest.mark.parametrize("mark", ["(Continued)", "(continued)", "- Continued", "\u2013 Continued",
                                  "\u2014 Continued", ", continued"])
def test_a_running_continued_header_is_dropped_and_does_not_split_the_notes(mark):
    first, second = _notes_body("Note 1 - Basis."), _notes_body("Note 2 - Leases.")
    html = _divs("Notes to Consolidated Financial Statements", first,
                 f"Notes to Consolidated Financial Statements {mark}", second, "Item 9. Changes")
    assert split_annual_report(html) == {"notes": f"{first}\n\n{second}"}


def test_a_heading_with_a_trailing_full_stop_is_a_notes_heading():
    body = _notes_body("Note 1 - Basis.")
    assert split_annual_report(_divs("Notes to Consolidated Financial Statements.", body)) == {"notes": body}


def test_notes_of_fewer_than_two_hundred_words_are_left_out():
    html = _divs("Notes to Consolidated Financial Statements", "Note 1 - Basis.", "Item 9. Changes")
    assert split_annual_report(html) == {}


@pytest.mark.parametrize("header", ["Item 8", "PART II"])
def test_a_label_repeated_on_every_page_does_not_cut_the_notes(header):
    pages = [_notes_body(f"Note {number} - Policy.") for number in range(1, 6)]
    html = _divs("Item 8. Financial Statements and Supplementary Data", "Notes to Consolidated Financial Statements",
                 *(part for page in pages for part in (page, header)), "Item 9. Changes in and Disagreements", "None.")
    assert split_annual_report(html) == {"notes": "\n\n".join(pages)}


def test_a_repeated_label_is_read_whatever_its_case_and_full_stop():
    pages = [f"Page {number} of the business." for number in range(1, 5)]
    html = _divs("Item 1. Business", pages[0], "ITEM 1.", pages[1], "Item 1", pages[2], "item 1.", pages[3],
                 "Part I", "PART I.", "part i", "Item 1A. Risk Factors", "Widgets may fall out of fashion.")
    assert split_annual_report(html) == {"business": "\n\n".join(pages),
                                         "risk_factors": "Widgets may fall out of fashion."}


def test_a_bare_label_that_appears_twice_still_ends_the_section_before_it():
    first, second = _notes_body("Note 1 - Basis."), _notes_body("Note 2 - Leases.")
    html = _divs("Notes to Consolidated Financial Statements", first, "Item 8", second, "Item 8", "More text.")
    assert split_annual_report(html) == {"notes": first}


def _heading_row(label, title):
    return f"<table><tr><td>{label}</td><td>{title}</td></tr></table>"


def test_a_heading_whose_label_and_title_sit_in_two_table_cells_opens_and_ends_sections():
    html = "".join([
        _heading_row("Item 1.", "Business"), "<div>We make widgets.</div>",
        _heading_row("Item 1A.", "Risk Factors"), "<div>Widgets may fall out of fashion.</div>",
        _heading_row("Item 2.", "Properties"), "<div>We own a factory.</div>",
        _heading_row("ITEM 7.", "MANAGEMENT’S DISCUSSION AND ANALYSIS"), "<div>Sales grew.</div>",
        _heading_row("Item 8.", "Financial Statements"), "<div>See the statements.</div>",
    ]).encode()
    assert split_annual_report(html) == {"business": "We make widgets.",
                                         "risk_factors": "Widgets may fall out of fashion.",
                                         "management_discussion": "Sales grew."}


@pytest.mark.parametrize("dash", ["—", "–", "-", " — "])
def test_a_heading_whose_label_and_title_are_joined_by_a_dash_opens_and_ends_sections(dash):
    html = _divs(f"Item 1{dash}Business", "We make widgets.", f"Item 1A{dash}Risk Factors", "Widgets may fail.",
                 f"Item 7{dash}Management's Discussion and Analysis (amounts in millions)", "Sales grew.",
                 f"Item 8{dash}Financial Statements and Supplementary Data", "See the statements.")
    assert split_annual_report(html) == {"business": "We make widgets.", "risk_factors": "Widgets may fail.",
                                         "management_discussion": "Sales grew."}


def test_a_two_cell_heading_opens_and_ends_sections_while_its_label_runs_as_a_page_header():
    business = ["We make widgets.", "Widgets are sold worldwide.", "We employ people."]
    risks = ["Widgets may fall out of fashion.", "Suppliers may fail.", "Rates may rise."]
    html = "".join([
        _heading_row("Item 1.", "Business"), *(f"<div>{text}</div><div>Item 1</div>" for text in business),
        _heading_row("Item 1A.", "Risk Factors"), *(f"<div>{text}</div><div>Item 1A</div>" for text in risks),
        _heading_row("Item 1B.", "Unresolved Staff Comments"), "<div>None.</div>",
    ]).encode()
    assert split_annual_report(html) == {"business": "\n\n".join(business), "risk_factors": "\n\n".join(risks)}


def test_a_table_of_contents_in_two_cells_opens_no_section():
    html = "".join([
        "<table><tr><td>Item 1.</td><td>Business</td><td>3</td></tr>",
        "<tr><td>Item 1A.</td><td>Risk Factors</td><td>9</td></tr></table>",
        "<div>Forward-looking statements are uncertain.</div>",
        _heading_row("Item 1.", "Business"), "<div>We make widgets.</div>",
    ]).encode()
    assert split_annual_report(html) == {"business": "We make widgets."}


def test_a_heading_table_with_the_label_in_one_row_and_the_title_in_the_next_opens_its_section():
    html = ("<table><tr><td>Item 1.</td></tr><tr><td>Business</td></tr></table><div>We make widgets.</div>"
            "<table><tr><td>Item 1A.</td></tr><tr><td>Risk Factors</td></tr></table><div>Widgets may fail.</div>"
            "<table><tr><td>Item 2.</td></tr><tr><td>Properties</td></tr></table><div>A factory.</div>").encode()
    assert split_annual_report(html) == {"business": "We make widgets.", "risk_factors": "Widgets may fail."}


def test_a_heading_whose_long_title_wraps_into_a_second_row_opens_its_section():
    html = ("<table><tr><td>Item 7.</td><td>Management’s Discussion and Analysis of Financial Condition</td></tr>"
            "<tr><td></td><td>and Results of Operations</td></tr></table><div>Sales grew.</div>"
            "<table><tr><td>Item 7A.</td><td>Quantitative and Qualitative Disclosures</td></tr>"
            "<tr><td></td><td>About Market Risk</td></tr></table><div>Rates matter.</div>"
            "<table><tr><td>Item 8.</td><td>Financial Statements</td></tr></table><div>Statements.</div>").encode()
    assert split_annual_report(html) == {"management_discussion": "Sales grew.", "market_risk": "Rates matter."}
