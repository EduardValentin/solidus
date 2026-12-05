from solidus.sources.text.html_text import html_to_text


def test_table_rows_stay_on_one_line():
    html = b"<table><tr><td>Revenues</td><td>$ 11,097</td></tr></table><p>Net income rose.</p>"
    assert html_to_text(html) == "Revenues | $ 11,097\n\nNet income rose."


def test_rows_of_one_table_are_consecutive_lines_and_empty_cells_are_dropped():
    html = b"<table><tr><td>Revenues</td><td></td><td>$ 260</td></tr><tr><td>Net income</td><td>$ 31</td></tr></table>"
    assert html_to_text(html) == "Revenues | $ 260\nNet income | $ 31"


def test_block_elements_become_paragraphs_and_whitespace_collapses():
    html = b"<div><span>First   line\n of text.</span></div><h2>Heading</h2><ul><li>One</li><li>Two</li></ul>"
    assert html_to_text(html) == "First line of text.\n\nHeading\n\nOne\n\nTwo"


def test_scripts_styles_and_the_inline_xbrl_header_are_dropped():
    html = (
        b'<html xmlns:ix="http://www.xbrl.org/2013/inlineXBRL"><head><style>p { color: red; }</style></head><body>'
        b'<div style="display:none"><ix:header><ix:hidden>HiddenFact</ix:hidden></ix:header></div>'
        b"<script>var tracking = 1;</script><p>Visible text.</p></body></html>"
    )
    assert html_to_text(html) == "Visible text."


def test_inline_xbrl_tags_keep_their_visible_text():
    html = (
        b'<p>Revenues were $<ix:nonFraction name="us-gaap:Revenues" contextRef="c1">11,097</ix:nonFraction>'
        b" million.</p>"
    )
    assert html_to_text(html) == "Revenues were $11,097 million."


def test_text_after_a_dropped_element_is_kept():
    assert html_to_text(b"<p>Before<script>x()</script> after.</p>") == "Before after."


def test_an_empty_document_has_no_text():
    assert html_to_text(b"") == ""


def test_an_edgar_document_wrapper_and_its_title_are_dropped():
    html = (
        b"<DOCUMENT>\n<TYPE>EX-99.1\n<SEQUENCE>2\n<FILENAME>q1fy27exhibit991er.htm\n<DESCRIPTION>EX-99.1\n<TEXT>\n"
        b"<html><head><title>Document</title></head><body><p>NIKE, Inc. Reports</p></body></html>\n</TEXT>\n</DOCUMENT>"
    )
    assert html_to_text(html) == "NIKE, Inc. Reports"


def test_a_plain_document_gives_its_body_text_only():
    html = b"<html><head><title>Exhibit 99.1</title></head><body><p>Body text.</p></body></html>"
    assert html_to_text(html) == "Body text."
