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
