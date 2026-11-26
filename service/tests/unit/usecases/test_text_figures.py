import hashlib
import sqlite3
from contextlib import closing
from datetime import UTC, datetime

import pytest

from database_states import a_writer_holding_the_lock, free_pages, leave_free_pages
from research_data.domain.records import Company
from research_data.store.sqlite_store import SCHEMA_VERSION, SqliteStore
from research_data.usecases.ports import DatabaseBusy
from research_data.usecases import text_figures
from research_data.usecases.text_figures import SCALES, record_text_figure

DOCUMENT = "tickers/NKE/.raw/documents/NKE/press-release-2026-06-30.md"
GUIDANCE = "We expect full-year revenue of approximately $12.5 billion."
FINGERPRINT = hashlib.sha256(GUIDANCE.encode("utf-8")).hexdigest()
TEXT = f"""NIKE, Inc. Reports Fiscal 2026 Fourth Quarter Results

Revenues rose 3 percent to $11,697 million. Diluted loss per share was (0.14) dollars.
{GUIDANCE} Gross margin is expected to reach 42.5 percent.
Other revenue was $112.5 million and royalties $12.55 million.
Licensing revenue was $12.5 million in the quarter.
(Dollars in millions, except per share data)
Revenues | 11,697 | 12,500
Operating margin fell -3.2 percent while guidance ranges 10-12 percent.
Cash reached $11.2B at year end.
Diluted earnings per share | 3.95 | 4.10
The board declared a quarterly dividend of $.25 per share.
Net loss per share was ($0.14) and adjusted loss $(0.14) versus ( 0.14 ) a year ago.
Margin moved \u20133.2 percent and then - 3.2 points.
Supply recovered after COVID-19 disruptions.
Basic earnings were 0.14 per share last year.
Other expense was (
0.27) per share in the year.
Segment revenue was $12.5 million, a billion-dollar goal.
Backlog reached $12.5-billion in total. Debt fell to $12.5 mn this quarter. Cash rose to $12.5 bln this quarter.
Download speed of 12 Mbps on average.
We expect revenue of $12.5 to $13.0 billion next year.
Range A was $12.5-$13.0 billion and range B was $12.5\u201313.0 billion in total.
The net loss was (12.5) million for the period. The net loss was ($12.5 million) in the year.
Loss per share was (US$0.14) and (\u00a50.14) and -US$0.14 overall.
Weighted average diluted shares | 1,480.2 | 1,500.1
Gross margin | 44.7% | 43.5%
Its share of revenue was 12.5 percent of the $11 million total.
Employees numbered 83,700 at the end of the year.
Costs were 12.5 thou\u017fand and then 12.5 m\u0130llion overall.
We repurchased 10.2 million shares ($1.1 billion) during the quarter.
The remaining amount ($12.5 million) will be paid next year.
Interest expense was (14) for the year.
NIKE Direct store count by region
NIKE Direct stores | 1,018 | 1,034
Summary Compensation Table
Elliott Hill | 2026 | 1,500,000 | 25,000,000
Loss per share was (US $0.14) in total. Adjusted earnings per share was $0.14 this year.
Highlights \u2013 EPS $0.14 for the quarter. Earnings per share (EPS $0.14) rose. Loss was (CAD $0.14) overall.
Fees \u2013 A $5 fee applies to each order.
"""
NBSP_TEXT = "Outlook: We expect full-year\nrevenue of approximately  $12.5\r\n billion. More text follows.\n"


def record(context, **overrides):
    arguments = {"subject": "NKE", "ticker": "NKE", "name": "revenue_guidance", "period": "FY2027",
                 "number_as_written": "12.5", "scale": "billions", "unit": "USD", "document": DOCUMENT,
                 "passage": GUIDANCE} | overrides
    return record_text_figure(context, **arguments)


def write_document(context, text, path=DOCUMENT):
    context.files.save(path, text)


def stored_figures(context):
    with closing(context.store("NKE")) as store:
        return store.rows("text_figures", "NKE")


def refused(reason):
    return {"stored": False, "reason": reason, "value": None}


def test_a_subject_that_was_never_collected_is_refused_and_nothing_is_written(sqlite_context_mini):
    write_document(sqlite_context_mini, TEXT)

    assert record(sqlite_context_mini) == refused("NKE has not been collected")
    assert not sqlite_context_mini.database_path("NKE").exists()


def test_a_database_without_its_subject_is_refused_as_not_collected(sqlite_context_mini):
    write_document(sqlite_context_mini, TEXT)
    with closing(sqlite_context_mini.store("NKE")) as store:
        store.upsert_company(Company("ADDYY", "0000000003", "adidas", "--12-31"), "peer",
                             datetime(2026, 11, 19, tzinfo=UTC))

    assert record(sqlite_context_mini) == refused("NKE has not been collected")
    assert stored_figures(sqlite_context_mini) == []


def _collected_nke(context):
    with closing(context.store("NKE")) as store:
        store.upsert_company(Company("NKE", "0000320187", "NIKE, Inc.", "--05-31"), "subject",
                             datetime(2026, 11, 19, tzinfo=UTC))
    return context


@pytest.fixture
def collected_nke(context_mini):
    return _collected_nke(context_mini)


@pytest.fixture
def context_with_document(collected_nke):
    write_document(collected_nke, TEXT)
    return collected_nke


@pytest.fixture
def context_with_nbsp_document(collected_nke):
    write_document(collected_nke, NBSP_TEXT)
    return collected_nke


@pytest.fixture
def sqlite_collected_nke(sqlite_context_mini):
    return _collected_nke(sqlite_context_mini)


@pytest.fixture
def sqlite_context_with_document(sqlite_collected_nke):
    write_document(sqlite_collected_nke, TEXT)
    return sqlite_collected_nke


def test_a_quoted_figure_is_stored_with_the_value_computed_from_the_text(context_with_document):
    result = record(context_with_document, number_as_written="12.5", scale="billions", unit="USD",
                    passage="We expect full-year revenue of approximately $12.5 billion.")
    assert result == {"stored": True, "reason": None, "value": 12_500_000_000.0}


def test_a_passage_that_is_not_in_the_document_is_refused(context_with_document):
    result = record(context_with_document, number_as_written="12.5", scale="billions", unit="USD",
                    passage="We expect full-year revenue of approximately $12.5 billion next year.")
    assert result["stored"] is False and result["reason"] == "the passage is not in the document"


def test_a_number_that_is_not_in_the_passage_is_refused(context_with_document):
    result = record(context_with_document, number_as_written="13.5", scale="billions", unit="USD",
                    passage="We expect full-year revenue of approximately $12.5 billion.")
    assert result["reason"] == "13.5 does not appear in the passage"


def test_whitespace_differences_do_not_block_a_match(context_with_nbsp_document):
    assert record(context_with_nbsp_document, number_as_written="12.5", scale="billions", unit="USD",
                  passage="revenue of approximately $12.5 billion")["stored"] is True


@pytest.mark.parametrize("passage", [
    "We expect full-year revenue of approximately $12.5 billion.",
    "We expect full-year\nrevenue of approximately\n$12.5 billion."])
def test_a_passage_is_found_in_a_paragraph_saved_on_one_line(collected_nke, passage):
    write_document(collected_nke, "Outlook: We expect full-year revenue of approximately $12.5 billion. More follows.")
    assert record(collected_nke, passage=passage)["stored"] is True


def test_a_document_outside_the_raw_folder_is_refused(context_with_document):
    assert record(context_with_document, document="../../../etc/passwd", number_as_written="1",
                  scale="units", unit="count", passage="1")["reason"] == "the document is not under the raw folder"


def add_document_row(context, kind, url=None, saved_at=None):
    with closing(context.store("NKE")) as store:
        store.add_document("NKE", kind, "" if kind == "web" else "0000320187-26-000042", None, DOCUMENT,
                           url=url, saved_at=saved_at)


def stored_figure(document_source, passage):
    return [{"ticker": "NKE", "name": "revenue_guidance", "period": "FY2027", "value": 12_500_000_000.0,
             "unit": "USD", "document": DOCUMENT, "passage": passage, "passage_sha256": FINGERPRINT,
             **document_source}]


NO_SOURCE = {"source_url": None, "saved_at": None}
SPACED_GUIDANCE = "We expect full-year  revenue\nof approximately $12.5 billion."


def test_a_figure_from_an_sec_document_keeps_its_passage_and_a_fingerprint(sqlite_context_with_document):
    add_document_row(sqlite_context_with_document, "press_release")
    record(sqlite_context_with_document, ticker="nke", passage=SPACED_GUIDANCE)
    assert stored_figures(sqlite_context_with_document) == stored_figure(NO_SOURCE, SPACED_GUIDANCE)


def test_a_figure_from_a_web_document_keeps_a_pointer_and_never_the_words(sqlite_context_with_document):
    add_document_row(sqlite_context_with_document, "web", url="https://investor.nike.example.com/q4",
                     saved_at=datetime(2026, 11, 19, 12, 0, tzinfo=UTC))
    assert record(sqlite_context_with_document, passage=SPACED_GUIDANCE)["stored"] is True
    assert stored_figures(sqlite_context_with_document) == stored_figure(
        {"source_url": "https://investor.nike.example.com/q4", "saved_at": "2026-11-19T12:00:00+00:00"}, None)


def test_a_figure_from_a_file_with_no_document_row_keeps_no_words(sqlite_context_with_document):
    assert record(sqlite_context_with_document)["stored"] is True
    assert stored_figures(sqlite_context_with_document) == stored_figure(NO_SOURCE, None)


@pytest.mark.parametrize("overrides, reason", [
    ({"subject": "NKE!"}, "NKE! is not a valid ticker symbol"),
    ({"ticker": ""}, " is not a valid ticker symbol"),
    ({"scale": "hundreds"}, "scale must be one of units, thousands, millions, billions"),
    ({"unit": "EUR"}, "unit must be one of USD, USD per share, percent, count"),
    ({"name": "  "}, "name and period are required"),
    ({"period": ""}, "name and period are required"),
    ({"document": "tickers/NKE/notes.md"}, "the document is not under the raw folder"),
    ({"document": "tickers/AAPL/.raw/documents/AAPL/press-release.md"}, "the document is not under the raw folder"),
    ({"document": "tickers/NKE/.raw/../THESIS.md"}, "the document is not under the raw folder"),
    ({"document": "tickers/NKE/.raw/documents/NKE/missing.md"}, "the document does not exist"),
    ({"document": "tickers/NKE/.raw/documents/NKE"}, "the document does not exist"),
    ({"number_as_written": "12.5bn"}, "12.5bn is not a number"),
    ({"number_as_written": "1,23"}, "1,23 is not a number"),
    ({"number_as_written": "(12.5"}, "(12.5 is not a number"),
    ({"number_as_written": ""}, " is not a number"),
    ({"number_as_written": "3", "passage": "rose 3 percent"}, "the passage is too short to verify"),
    ({"passage": "we expect full-year revenue of approximately $12.5 billion."}, "the passage is not in the document"),
    ({"number_as_written": "12"}, "12 does not appear in the passage"),
])
def test_each_refusal_gives_its_reason_and_stores_nothing(sqlite_context_with_document, overrides, reason):
    assert record(sqlite_context_with_document, **overrides) == refused(reason)
    assert stored_figures(sqlite_context_with_document) == []


def test_an_absolute_path_is_refused(sqlite_context_with_document):
    absolute = str(sqlite_context_with_document.workspace / DOCUMENT)
    assert record(sqlite_context_with_document, document=absolute) == refused("the document is not under the raw folder")


def test_a_symlink_that_leaves_the_raw_folder_is_refused(sqlite_context_with_document, tmp_path):
    outside = tmp_path / "outside.md"
    outside.write_text(TEXT, encoding="utf-8")
    link = sqlite_context_with_document.workspace / "tickers/NKE/.raw/documents/NKE/link.md"
    link.symlink_to(outside)
    assert record(sqlite_context_with_document, document="tickers/NKE/.raw/documents/NKE/link.md") == refused(
        "the document is not under the raw folder")


@pytest.mark.parametrize("passage", [
    "Other revenue was $112.5 million and royalties",
    "and royalties $12.55 million.",
])
def test_a_number_inside_a_longer_number_does_not_match(context_with_document, passage):
    assert record(context_with_document, scale="millions", passage=passage) == refused(
        "12.5 does not appear in the passage")


def test_a_parenthesised_negative_is_stored_negative(context_with_document):
    result = record(context_with_document, name="diluted_eps", period="Q4 FY2026", number_as_written="(0.14)",
                    scale="units", unit="USD per share", passage="Diluted loss per share was (0.14) dollars.")
    assert result == {"stored": True, "reason": None, "value": -0.14}


def test_a_number_with_thousands_commas_is_parsed(context_with_document):
    result = record(context_with_document, name="revenue", period="Q4 FY2026", number_as_written="11,697",
                    scale="millions", passage="Revenues rose 3 percent to $11,697 million.")
    assert result == {"stored": True, "reason": None, "value": 11_697_000_000.0}


def test_a_percent_figure_is_stored_in_percent(sqlite_context_with_document):
    result = record(sqlite_context_with_document, name="gross_margin_guidance", number_as_written="42.5", scale="units",
                    unit="percent", passage="Gross margin is expected to reach 42.5 percent.")
    assert result == {"stored": True, "reason": None, "value": 42.5}
    assert stored_figures(sqlite_context_with_document)[0]["unit"] == "percent"


def test_recording_the_same_figure_again_replaces_it(sqlite_context_with_document):
    record(sqlite_context_with_document)
    record(sqlite_context_with_document, number_as_written="11,697", scale="millions",
           passage="Revenues rose 3 percent to $11,697 million.")
    figures = stored_figures(sqlite_context_with_document)
    assert [(f["name"], f["period"], f["value"]) for f in figures] == [
        ("revenue_guidance", "FY2027", 11_697_000_000.0)]


def test_a_transcript_saved_directly_under_the_raw_folder_is_accepted(collected_nke):
    write_document(collected_nke, f"Operator: Welcome. CFO: {GUIDANCE}\n", "tickers/NKE/.raw/q4-fy2026-call.txt")
    assert record(collected_nke, document="tickers/NKE/.raw/q4-fy2026-call.txt")["stored"] is True


@pytest.mark.parametrize("number, passage", [
    ("12.5", "12.5 million and royalties"),
    ("12.5", "million and royalties $12.5"),
    ("112", "Other revenue was $112"),
    ("12", "Revenues | 11,697 | 12,500"),
])
def test_a_passage_edge_cannot_hide_part_of_a_longer_number(context_with_document, number, passage):
    assert record(context_with_document, number_as_written=number, scale="millions", passage=passage) == refused(
        f"{number} does not appear in the passage")


def test_a_positive_number_does_not_match_a_bracketed_negative(context_with_document):
    assert record(context_with_document, number_as_written="0.14", scale="units", unit="USD per share",
                  passage="Diluted loss per share was (0.14) dollars.") == refused(
        "0.14 is written as a negative in the passage")


def test_a_positive_number_does_not_match_a_minus_sign(context_with_document):
    assert record(context_with_document, number_as_written="3.2", scale="units", unit="percent",
                  passage="Operating margin fell -3.2 percent while") == refused(
        "3.2 is written as a negative in the passage")


def test_a_negative_quoted_as_written_is_stored_negative(context_with_document):
    assert record(context_with_document, number_as_written="-3.2", scale="units", unit="percent",
                  passage="Operating margin fell -3.2 percent while")["value"] == -3.2


def test_the_end_of_a_range_stays_positive(context_with_document):
    assert record(context_with_document, number_as_written="12", scale="units", unit="percent",
                  passage="guidance ranges 10-12 percent.")["value"] == 12.0


LICENSING = "Licensing revenue was $12.5 million in the quarter."
TABLE_ROW = "Revenues | 11,697 | 12,500"
HEADING = "(Dollars in millions, except per share data)"


def test_a_scale_the_text_contradicts_is_refused(context_with_document):
    assert record(context_with_document, scale="billions", passage=LICENSING) == refused(
        "the passage says millions, not billions")


def test_a_scale_the_text_does_not_say_is_refused(context_with_document):
    assert record(context_with_document, number_as_written="11,697", scale="thousands", passage=TABLE_ROW) == refused(
        "the text does not say thousands; quote the heading that does in scale_passage")


def test_a_table_row_needs_the_heading_that_gives_its_scale(context_with_document):
    assert record(context_with_document, number_as_written="11,697", scale="millions", passage=TABLE_ROW) == refused(
        "the text does not say millions; quote the heading that does in scale_passage")
    assert record(context_with_document, number_as_written="11,697", scale="millions", passage=TABLE_ROW,
                  scale_passage=HEADING) == {"stored": True, "reason": None, "value": 11_697_000_000.0}


def test_a_scale_passage_must_be_in_the_document(context_with_document):
    assert record(context_with_document, number_as_written="11,697", scale="millions", passage=TABLE_ROW,
                  scale_passage="(Dollars in millions)") == refused("the scale passage is not in the document")


def test_a_scale_passage_must_say_the_scale(context_with_document):
    assert record(context_with_document, number_as_written="11,697", scale="billions", passage=TABLE_ROW,
                  scale_passage=HEADING) == refused(
        "the text does not say billions; quote the heading that does in scale_passage")


def test_an_abbreviated_scale_after_the_number_is_accepted(context_with_document):
    assert record(context_with_document, number_as_written="11.2", scale="billions",
                  passage="Cash reached $11.2B at year end.")["value"] == 11_200_000_000.0


def test_a_scaled_number_recorded_as_units_is_refused(context_with_document):
    assert record(context_with_document, scale="units") == refused("the passage says billions, not units")
    assert record(context_with_document, number_as_written="11.2", scale="units",
                  passage="Cash reached $11.2B at year end.") == refused("the passage says billions, not units")


def test_a_document_too_large_to_verify_is_refused(context_with_document, monkeypatch):
    monkeypatch.setattr(text_figures, "MAXIMUM_DOCUMENT_BYTES", 100)
    assert record(context_with_document) == refused("the document is too large to verify")


def test_the_document_is_stored_as_its_resolved_path(sqlite_context_with_document):
    record(sqlite_context_with_document, document="tickers/NKE/.raw/documents/../documents/NKE/press-release-2026-06-30.md")
    assert stored_figures(sqlite_context_with_document)[0]["document"] == DOCUMENT


@pytest.mark.parametrize("argument, value", [
    ("passage", None), ("subject", None), ("number_as_written", 12.5), ("document", None), ("scale_passage", 5)])
def test_an_argument_that_is_not_text_is_refused(sqlite_context_with_document, argument, value):
    assert record(sqlite_context_with_document, **{argument: value}) == refused(f"{argument} must be text")
    assert stored_figures(sqlite_context_with_document) == []


def test_a_number_after_a_leading_dot_is_part_of_a_longer_number(context_with_document):
    dividend = "a quarterly dividend of $.25 per share"
    assert record(context_with_document, number_as_written="25", scale="units", unit="USD per share",
                  passage=dividend) == refused("25 does not appear in the passage")
    assert record(context_with_document, number_as_written=".25", scale="units", unit="USD per share",
                  passage=dividend)["value"] == 0.25
    assert record(context_with_document, name="revenue", number_as_written="697", scale="millions",
                  passage="Revenues rose 3 percent to $11,697 million.") == refused(
        "697 does not appear in the passage")


LOSSES = "Net loss per share was ($0.14) and adjusted loss $(0.14) versus ( 0.14 ) a year ago."


@pytest.mark.parametrize("passage", ["Net loss per share was ($0.14) and", "and adjusted loss $(0.14) versus",
                                     "versus ( 0.14 ) a year ago."])
def test_a_bracketed_negative_is_read_from_the_document(context_with_document, passage):
    def per_share(number):
        return record(context_with_document, name="eps", number_as_written=number, scale="units",
                      unit="USD per share", passage=passage)
    assert per_share("0.14") == refused("0.14 is written as a negative in the passage")
    assert per_share("(0.14)")["value"] == -0.14
    assert per_share("-0.14")["value"] == -0.14


def test_an_en_dash_or_a_spaced_minus_is_a_negative(context_with_document):
    def margin(number, passage):
        return record(context_with_document, name="margin", number_as_written=number, scale="units",
                      unit="percent", passage=passage)
    assert margin("3.2", "Margin moved \u20133.2 percent and") == refused("3.2 is written as a negative in the passage")
    assert margin("-3.2", "Margin moved \u20133.2 percent and")["value"] == -3.2
    assert margin("3.2", "and then - 3.2 points.") == refused("3.2 is written as a negative in the passage")


def test_a_dash_after_a_letter_or_digit_is_not_a_minus(context_with_document):
    assert record(context_with_document, number_as_written="19", scale="units", unit="count",
                  passage="Supply recovered after COVID-19 disruptions.")["value"] == 19.0
    assert record(context_with_document, number_as_written="12", scale="units", unit="percent",
                  passage="guidance ranges 10-12 percent.")["value"] == 12.0


def test_a_negative_request_on_a_positive_text_is_refused(context_with_document):
    assert record(context_with_document, number_as_written="(0.14)", scale="units", unit="USD per share",
                  passage="Basic earnings were 0.14 per share last year.") == refused(
        "(0.14) is not written as a negative in the passage")


def test_a_bracket_on_the_previous_line_still_makes_a_negative(context_with_document):
    assert record(context_with_document, number_as_written="0.27", scale="units", unit="USD per share",
                  passage="0.27) per share in the year.") == refused("0.27 is written as a negative in the passage")


def test_the_scale_after_the_number_overrules_a_scale_word_elsewhere(context_with_document):
    assert record(context_with_document, scale="billions",
                  passage="Segment revenue was $12.5 million, a billion-dollar goal.") == refused(
        "the passage says millions, not billions")


@pytest.mark.parametrize("passage, scale", [
    ("Backlog reached $12.5-billion in total.", "billions"),
    ("Debt fell to $12.5 mn this quarter.", "millions"),
    ("Cash rose to $12.5 bln this quarter.", "billions"),
])
def test_other_ways_of_writing_a_scale_are_recognised(context_with_document, passage, scale):
    assert record(context_with_document, scale="units", passage=passage) == refused(
        f"the passage says {scale}, not units")
    assert record(context_with_document, scale=scale, passage=passage)["value"] == 12.5 * SCALES[scale]


def test_a_unit_that_starts_with_a_scale_letter_is_not_a_scale(context_with_document):
    assert record(context_with_document, name="speed", number_as_written="12", scale="units", unit="count",
                  passage="Download speed of 12 Mbps on average.")["value"] == 12.0


def test_a_table_row_in_a_scaled_document_cannot_be_plain_dollars(context_with_document):
    assert record(context_with_document, number_as_written="11,697", scale="units", passage=TABLE_ROW) == refused(
        TABLE_REASON)
    assert record(context_with_document, number_as_written="11,697", scale="millions", passage=TABLE_ROW,
                  scale_passage=HEADING)["stored"] is True
    assert record(context_with_document, name="eps", number_as_written="3.95", scale="units", unit="USD per share",
                  passage="Diluted earnings per share | 3.95 | 4.10")["value"] == 3.95


def test_a_passage_that_occurs_too_often_is_refused(collected_nke):
    write_document(collected_nke, "1 " * 1_100)
    assert record(collected_nke, number_as_written="1", scale="millions", unit="count",
                  passage="1 1 1 1 1 1 1 1 1 1 1") == refused(
        "the passage occurs too many times to verify; quote a longer passage")


@pytest.mark.parametrize("passage", [
    "We expect revenue of $12.5 to $13.0 billion next year.",
    "Range A was $12.5-$13.0 billion and",
    "range B was $12.5\u201313.0 billion in total.",
])
def test_a_range_with_its_scale_at_the_end_cannot_be_plain_dollars(context_with_document, passage):
    assert record(context_with_document, scale="units", passage=passage) == refused(
        "the passage mentions billions; record the figure with that scale, or quote a passage that does not mention one")
    assert record(context_with_document, scale="billions", passage=passage)["value"] == 12_500_000_000.0


def test_a_bracketed_figure_before_its_scale_word_needs_that_scale(context_with_document):
    passage = "The net loss was (12.5) million for the period."
    assert record(context_with_document, number_as_written="(12.5)", scale="units", passage=passage) == refused(
        "the passage mentions millions; record the figure with that scale, or quote a passage that does not mention one")
    assert record(context_with_document, number_as_written="(12.5)", scale="millions",
                  passage=passage)["value"] == -12_500_000.0


def test_a_percent_figure_beside_a_scale_word_is_stored(context_with_document):
    assert record(context_with_document, name="share", number_as_written="12.5", scale="units", unit="percent",
                  passage="Its share of revenue was 12.5 percent of the $11 million total.")["value"] == 12.5


def test_a_count_without_a_scale_word_is_stored(context_with_document):
    assert record(context_with_document, name="employees", number_as_written="83,700", scale="units", unit="count",
                  passage="Employees numbered 83,700 at the end of the year.")["value"] == 83_700.0


def test_a_scale_word_inside_the_brackets_allows_either_sign(context_with_document):
    passage = "The net loss was ($12.5 million) in the year."
    assert record(context_with_document, scale="millions", passage=passage)["value"] == 12_500_000.0
    assert record(context_with_document, number_as_written="-12.5", scale="millions",
                  passage=passage)["value"] == -12_500_000.0


@pytest.mark.parametrize("passage", ["Loss per share was (US$0.14) and", "and (\u00a50.14) and -US$0.14"])
def test_a_currency_prefix_inside_the_brackets_keeps_the_negative(context_with_document, passage):
    def per_share(number):
        return record(context_with_document, name="eps", number_as_written=number, scale="units",
                      unit="USD per share", passage=passage)
    assert per_share("0.14") == refused("0.14 is written as a negative in the passage")
    assert per_share("(0.14)")["value"] == -0.14


def test_a_minus_before_a_currency_prefix_is_a_negative(context_with_document):
    assert record(context_with_document, name="eps", number_as_written="-0.14", scale="units", unit="USD per share",
                  passage="(\u00a50.14) and -US$0.14 overall.")["value"] == -0.14


TABLE_REASON = (
    "this document states table amounts in millions; record the row with that scale and quote the heading in "
    "scale_passage, or, if this row's table is not in that scale, quote that table's own heading in scale_passage")
SHARES_ROW = "Weighted average diluted shares | 1,480.2 | 1,500.1"


def test_a_share_count_in_a_scaled_table_cannot_be_a_plain_count(context_with_document):
    assert record(context_with_document, name="diluted_shares", number_as_written="1,480.2", scale="units",
                  unit="count", passage=SHARES_ROW) == refused(
        TABLE_REASON)
    assert record(context_with_document, name="diluted_shares", number_as_written="1,480.2", scale="millions",
                  unit="count", passage=SHARES_ROW, scale_passage=HEADING)["value"] == 1_480_200_000.0


def test_a_percent_row_in_a_scaled_table_is_accepted_in_units(context_with_document):
    assert record(context_with_document, name="gross_margin", number_as_written="44.7", scale="units",
                  unit="percent", passage="Gross margin | 44.7% | 43.5%")["value"] == 44.7


def test_a_millions_of_dollars_heading_marks_a_scaled_table(collected_nke):
    path = "tickers/NKE/.raw/documents/NKE/annual-report-2026/financials.md"
    write_document(collected_nke, "(Millions of U.S. dollars)\nRevenues | 11,697 | 12,500\n", path)
    assert record(collected_nke, document=path, number_as_written="11,697", scale="units",
                  passage=TABLE_ROW) == refused(
        TABLE_REASON)


def test_non_ascii_lookalikes_of_scale_words_are_refused_without_error(context_with_document):
    assert record(context_with_document, scale="thousands",
                  passage="Costs were 12.5 thou\u017fand and then") == refused(
        "the text does not say thousands; quote the heading that does in scale_passage")
    assert record(context_with_document, scale="units", passage="and then 12.5 m\u0130llion overall.")["stored"] is False


def test_digits_missing_from_a_frequent_passage_do_not_appear(collected_nke):
    write_document(collected_nke, "1 " * 1_100)
    assert record(collected_nke, number_as_written="2", scale="units", unit="count",
                  passage="1 1 1 1 1 1 1 1 1 1 1") == refused("2 does not appear in the passage")


def test_a_positive_aside_in_brackets_with_a_scale_can_be_recorded(context_with_document):
    assert record(context_with_document, name="buyback", number_as_written="1.1", scale="billions",
                  passage="We repurchased 10.2 million shares ($1.1 billion) during the quarter.")["value"] == 1.1e9
    aside = "The remaining amount ($12.5 million) will be paid next year."
    assert record(context_with_document, scale="millions", passage=aside)["value"] == 12_500_000.0
    assert record(context_with_document, number_as_written="-12.5", scale="millions",
                  passage=aside)["value"] == -12_500_000.0


def test_brackets_without_a_scale_stay_negative(context_with_document):
    assert record(context_with_document, name="eps", number_as_written="0.14", scale="units", unit="USD per share",
                  passage="Net loss per share was ($0.14) and") == refused("0.14 is written as a negative in the passage")
    assert record(context_with_document, name="interest", number_as_written="14", scale="units",
                  passage="Interest expense was (14) for the year.") == refused(
        "14 is written as a negative in the passage")


STORES_ROW = "NIKE Direct stores | 1,018 | 1,034"


def test_an_unscaled_table_row_needs_its_own_heading(context_with_document):
    def stores(**overrides):
        return record(context_with_document, name="stores", number_as_written="1,018", scale="units", unit="count",
                      passage=STORES_ROW, **overrides)
    assert stores() == refused(TABLE_REASON)
    assert stores(scale_passage="NIKE Direct store count by region")["value"] == 1_018.0
    assert stores(scale_passage=HEADING) == refused(TABLE_REASON)
    assert stores(scale_passage="NIKE Direct store count by country") == refused(
        "the scale passage is not in the document")


def test_a_compensation_row_is_recorded_in_dollars_under_its_heading(context_with_document):
    assert record(context_with_document, name="salary", period="2026", number_as_written="1,500,000", scale="units",
                  passage="Elliott Hill | 2026 | 1,500,000 | 25,000,000",
                  scale_passage="Summary Compensation Table")["value"] == 1_500_000.0


def test_a_currency_prefix_separated_by_a_space_keeps_the_negative(context_with_document):
    def per_share(number, passage):
        return record(context_with_document, name="eps", number_as_written=number, scale="units",
                      unit="USD per share", passage=passage)
    assert per_share("0.14", "Loss per share was (US $0.14) in total.") == refused(
        "0.14 is written as a negative in the passage")
    assert per_share("(0.14)", "Loss per share was (US $0.14) in total.")["value"] == -0.14
    assert per_share("0.14", "Adjusted earnings per share was $0.14 this year.")["value"] == 0.14


def test_only_currency_codes_count_as_a_spaced_currency_prefix(context_with_document):
    def per_share(number, passage):
        return record(context_with_document, name="eps", number_as_written=number, scale="units",
                      unit="USD per share", passage=passage)
    assert per_share("0.14", "Highlights \u2013 EPS $0.14 for the quarter")["value"] == 0.14
    assert per_share("0.14", "per share (EPS $0.14) rose")["value"] == 0.14
    assert per_share("0.14", "Loss per share was (US $0.14) in total.") == refused(
        "0.14 is written as a negative in the passage")
    assert per_share("(0.14)", "Loss per share was (US $0.14) in total.")["value"] == -0.14
    assert per_share("(0.14)", "Loss was (CAD $0.14) overall.")["value"] == -0.14
    assert record(context_with_document, name="fee", number_as_written="5", scale="units",
                  passage="\u2013 A $5 fee applies to each order")["value"] == 5.0


def test_the_file_is_compact_after_the_write(sqlite_context_with_document):
    path = sqlite_context_with_document.database_path("NKE")
    SqliteStore(path).close()
    leave_free_pages(path)
    assert record(sqlite_context_with_document)["stored"] is True
    assert free_pages(path) == 0


def test_a_stored_figure_is_reported_stored_when_compaction_is_busy(sqlite_context_with_document, short_lock_timeout,
                                                                    monkeypatch):
    compact = SqliteStore._compact

    def compact_while_locked(store):
        with a_writer_holding_the_lock(sqlite_context_with_document.database_path("NKE")):
            compact(store)

    monkeypatch.setattr(SqliteStore, "_compact", compact_while_locked)
    assert record(sqlite_context_with_document)["stored"] is True
    assert [row["value"] for row in stored_figures(sqlite_context_with_document)] == [12.5e9]


def test_a_figure_for_a_busy_database_is_refused_and_not_stored(sqlite_context_with_document, short_lock_timeout):
    path = sqlite_context_with_document.database_path("NKE")
    SqliteStore(path).close()
    with a_writer_holding_the_lock(path):
        assert record(sqlite_context_with_document) == refused(str(DatabaseBusy()))
    assert stored_figures(sqlite_context_with_document) == []


def test_a_figure_for_a_database_of_another_schema_version_is_refused_and_not_stored(sqlite_context_with_document):
    path = sqlite_context_with_document.database_path("NKE")
    SqliteStore(path).close()
    with sqlite3.connect(path) as connection:
        connection.execute("UPDATE schema_version SET version = ?", (SCHEMA_VERSION + 1,))
    connection.close()
    assert record(sqlite_context_with_document) == refused(
        f"this database was written with schema version {SCHEMA_VERSION + 1}; "
        f"this service uses version {SCHEMA_VERSION}")
