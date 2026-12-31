from solidus.sources.sec.parse.facade import filing_html


def test_only_the_body_heading_is_marked_and_active_content_is_discarded():
    content = b"""<html><body onload="bad()"><!-- comment -->
        <p><a href="#business">Item 1. Business</a></p>
        <script>bad()</script><ix:header>hidden</ix:header>
        <h2 id="business">Item 1. <span>Business</span></h2>
        <a href="https://example.org">Outside</a><img src="bad" onerror="bad()">
        <iframe src="bad"></iframe><p style="font-weight:bold">Sales</p></body></html>"""

    result = filing_html(content)

    assert "default-src 'none'" in result
    assert "bad" not in result and "hidden" not in result and "https:" not in result
    assert 'style="font-weight:bold"' in result
    assert result.index('id="section-business"') > result.index('href="#business"')
    assert result.count('id="section-business"') == 1


def test_a_link_in_the_next_cell_marks_a_contents_entry_not_the_section():
    content = b"""<table><tr><td><p>Item 7A.</p></td>
        <td><a href="#risk">Market risk</a></td></tr></table>
        <p>Item 7A. Quantitative and Qualitative Disclosures about Market Risk.</p>"""

    result = filing_html(content)

    assert result.index('id="section-market_risk"') > result.index("</table>")


def test_print_layout_keeps_text_and_wraps_only_outer_tables():
    content = b"""<div style="width:8.5in"><img style="float:right;width:2in" src="portrait.jpg">
        <p>Letter</p><table><tr><td><table><tr><td>Amount</td></tr></table></td></tr></table>After</div>"""

    result = filing_html(content)

    assert "float:right" not in result
    assert result.count('class="filing-table"') == 1
    assert '<p>Letter</p><div class="filing-table"><table>' in result
    assert "<td>Amount</td></tr></table></td></tr></table></div>After" in result
