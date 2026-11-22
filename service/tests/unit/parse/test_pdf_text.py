import pytest

from pdf_pages import a_pdf
from research_data.domain.errors import MalformedPayload
from research_data.parse.pdf_text import pdf_to_text


def test_text_is_read_from_a_pdf():
    text = pdf_to_text(a_pdf("Revenue grew to $12.5 billion.", "Margins (adjusted) were 42.5 percent."))
    assert text == "Revenue grew to $12.5 billion.\n\nMargins (adjusted) were 42.5 percent."


def test_a_line_break_inside_a_paragraph_becomes_a_space():
    text = pdf_to_text(a_pdf("we are going to continue to take it 90\ndays at a time  for now,\n   \nA new paragraph starts here."))
    assert text == "we are going to continue to take it 90 days at a time for now,\n\nA new paragraph starts here."


def test_a_line_break_after_a_finished_sentence_stays_a_line_break():
    text = pdf_to_text(a_pdf("First sentence ends here.\nSecond one is a question?\nThird follows a colon:\nFourth is (bracketed)\nand last."))
    assert text == "First sentence ends here.\nSecond one is a question?\nThird follows a colon:\nFourth is (bracketed)\nand last."


def test_a_page_with_no_blank_lines_is_not_saved_as_one_line():
    sentences = [f"Sentence number {n} says something about the quarter." for n in range(6)]
    assert pdf_to_text(a_pdf("\n".join(sentences))).splitlines() == sentences


def test_a_sentence_broken_by_a_page_break_stays_split():
    text = pdf_to_text(a_pdf("we are going to continue to take it 90", "days at a time for now."))
    assert text == "we are going to continue to take it 90\n\ndays at a time for now."


@pytest.mark.parametrize("content", [b"", b"plain words", b"<html><body>a page</body></html>", b"%PDF-1.7 broken"])
def test_bytes_that_are_not_a_pdf_are_refused(content):
    with pytest.raises(MalformedPayload, match="not a readable PDF"):
        pdf_to_text(content)
