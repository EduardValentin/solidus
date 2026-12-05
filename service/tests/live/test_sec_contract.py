import re

import pytest

from solidus.sources.sec.parse.filing_index import locate_files
from solidus.sources.sec.parse.sec_json import (
    find_company,
    listed_companies,
    older_pages,
    parse_company,
    parse_company_facts,
    parse_filings,
)

NIKE = "0000320187"
ANNUAL_REPORT = "10-K"
OPTIONAL_FACT_FIELDS = {"start"}

pytestmark = pytest.mark.live


def fields_read_by(parser) -> set[str]:
    _, *field_lines = parser.__doc__.splitlines()
    fields = {match[1] for line in field_lines if (match := re.match(r"\s*(\w+): ", line))}
    assert fields, f"{parser.__name__} lists no fields in its docstring"
    return fields


@pytest.fixture(scope="module")
def submissions(live_source) -> dict:
    return live_source.submissions(NIKE)


def test_each_endpoint_still_has_the_fields_we_read(live_source, submissions):
    nike = next(entry for entry in live_source.company_tickers().values() if entry["ticker"] == "NKE")
    assert fields_read_by(find_company) <= nike.keys()
    assert fields_read_by(listed_companies) <= nike.keys()
    assert fields_read_by(parse_company) <= submissions.keys()
    assert fields_read_by(parse_filings) <= submissions["filings"]["recent"].keys()
    for page in submissions["filings"]["files"]:
        assert fields_read_by(older_pages) <= page.keys()
    entries = [
        entry
        for taxonomy in live_source.company_facts(NIKE)["facts"].values()
        for concept in taxonomy.values()
        for unit_entries in concept["units"].values()
        for entry in unit_entries
    ]
    required = fields_read_by(parse_company_facts) - OPTIONAL_FACT_FIELDS
    assert all(required <= entry.keys() for entry in entries)
    assert any(OPTIONAL_FACT_FIELDS <= entry.keys() for entry in entries)


def test_the_latest_annual_report_folder_has_the_files_we_read(live_source, submissions):
    latest = next(filing for filing in parse_filings(submissions) if filing.form == ANNUAL_REPORT)
    index = live_source.filing_index(NIKE, latest.accession)
    names = {item["name"] for item in index["directory"]["item"]}
    files = locate_files(index)
    assert {files.instance, files.presentation, files.calculation, files.labels, files.summary} <= names
