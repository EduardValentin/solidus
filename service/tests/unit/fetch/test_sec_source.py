import responses


def test_filing_urls_drop_dashes_and_leading_zeros(source):
    responses.get("https://www.sec.gov/Archives/edgar/data/320187/000032018726000088/index.json", json={})
    assert source.filing_index("0000320187", "0000320187-26-000088") == {}


def test_filing_file_returns_bytes(source):
    responses.get("https://www.sec.gov/Archives/edgar/data/320187/000032018726000088/a.htm", body=b"<html/>")
    assert source.filing_file("0000320187", "0000320187-26-000088", "a.htm") == b"<html/>"


def test_json_endpoints_return_parsed_dicts(source):
    responses.get("https://www.sec.gov/files/company_tickers.json", json={"0": {"ticker": "AAPL"}})
    responses.get("https://data.sec.gov/submissions/CIK0000320187.json", json={"a": 1})
    responses.get("https://data.sec.gov/submissions/CIK0000320187-submissions-001.json", json={"b": 2})
    responses.get("https://data.sec.gov/api/xbrl/companyfacts/CIK0000320187.json", json={"c": 3})
    assert source.company_tickers() == {"0": {"ticker": "AAPL"}}
    assert source.submissions("0000320187") == {"a": 1}
    assert source.submissions_page("CIK0000320187-submissions-001.json") == {"b": 2}
    assert source.company_facts("0000320187") == {"c": 3}
