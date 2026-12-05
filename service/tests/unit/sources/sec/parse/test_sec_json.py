import json
from datetime import date
from pathlib import Path

import pytest

from solidus.collection.ports.facade import UnknownTicker
from solidus.kernel.errors import MalformedPayload
from solidus.kernel.facade import ListedCompany
from solidus.sources.sec.parse.sec_json import (
    find_company,
    listed_companies,
    older_pages,
    parse_company,
    parse_company_facts,
    parse_filings,
    parse_reported_fiscal_years,
)

FIXTURES = Path(__file__).parents[4] / "fixtures" / "sec"


def load(name):
    return json.loads((FIXTURES / name).read_text())


@pytest.fixture
def tickers():
    return load("company_tickers_sample.json")


@pytest.fixture
def submissions():
    return load("submissions_AAPL_sample.json")


@pytest.fixture
def company_facts():
    return load("company_facts_prior_year_comparatives_sample.json")


def columns(**overrides):
    base = {
        "accessionNumber": ["0000320193-24-000001"],
        "form": ["8-K"],
        "filingDate": ["2024-05-02"],
        "reportDate": [""],
        "primaryDocument": ["a8k.htm"],
        "items": ["2.02,9.01"],
    }
    return base | overrides


def test_ticker_resolves_to_a_ten_digit_identifier(tickers):
    assert find_company(tickers, "aapl") == ("0000320193", "Apple Inc.")
    with pytest.raises(UnknownTicker):
        find_company(tickers, "NOPE")


def test_company_reads_name_cik_and_fiscal_year_end(submissions):
    company = parse_company(submissions | {"fiscalYearEnd": "0928"}, "aapl")
    assert company.ticker == "AAPL"
    assert company.cik == "0000320193"
    assert company.name == "Apple Inc."
    assert company.fiscal_year_end == "0928"


def test_the_listed_companies_are_read_in_order():
    payload = {
        "0": {"cik_str": 320187, "ticker": "NKE", "title": "NIKE, Inc."},
        "1": {"cik_str": 320193, "ticker": "AAPL", "title": "Apple Inc."},
    }
    assert listed_companies(payload) == [ListedCompany("NKE", "NIKE, Inc."), ListedCompany("AAPL", "Apple Inc.")]


def test_a_listed_company_without_a_title_is_malformed():
    with pytest.raises(MalformedPayload, match="ticker list.*title"):
        listed_companies({"0": {"cik_str": 320187, "ticker": "NKE"}})


@pytest.mark.parametrize("sic, expected", [("3021", "3021"), ("", None), (None, None)])
def test_the_sic_code_is_read_and_may_be_missing(submissions, sic, expected):
    payload = {key: value for key, value in submissions.items() if key != "sic"}
    if sic is not None:
        payload["sic"] = sic
    assert parse_company(payload | {"fiscalYearEnd": "0928"}, "aapl").sic == expected


def test_filings_keep_form_dates_and_items(submissions):
    filings = parse_filings(submissions)
    annual = next(f for f in filings if f.form == "10-K")
    assert annual.filed > annual.period_end and annual.accession.count("-") == 2
    current_report = next(f for f in filings if f.form == "8-K")
    assert current_report.items == "2.02,9.01"
    assert current_report.period_end is None


def test_filing_items_are_kept_as_listed():
    filing = parse_filings({"filings": {"recent": columns()}})[0]
    assert filing.items == "2.02,9.01"


def test_empty_report_date_becomes_no_period_end():
    filing = parse_filings({"filings": {"recent": columns()}})[0]
    assert filing.period_end is None


def test_a_page_is_parsed_from_its_top_level_arrays():
    filings = parse_filings(columns(items=[""]))
    assert [(f.accession, f.form, f.filed, f.items) for f in filings] == [
        ("0000320193-24-000001", "8-K", date(2024, 5, 2), "")
    ]


def test_older_pages_keep_only_those_reaching_the_date():
    submissions = {
        "filings": {
            "files": [
                {"name": "CIK-submissions-001.json", "filingFrom": "2015-01-01", "filingTo": "2019-12-31"},
                {"name": "CIK-submissions-002.json", "filingFrom": "2010-01-01", "filingTo": "2014-12-31"},
                {"name": "CIK-submissions-003.json", "filingFrom": "2019-06-01", "filingTo": "2020-01-01"},
            ]
        }
    }
    assert older_pages(submissions, date(2019, 12, 31)) == [
        "CIK-submissions-001.json",
        "CIK-submissions-003.json",
    ]


@pytest.mark.parametrize("entry", [
    {"name": "CIK-submissions-001.json", "filingTo": "end of 2019"},
    {"name": "CIK-submissions-001.json"},
    "CIK-submissions-001.json",
])
def test_a_malformed_older_page_entry_is_a_malformed_payload(entry):
    with pytest.raises(MalformedPayload):
        older_pages({"filings": {"files": [entry]}}, date(2019, 12, 31))


def test_facts_carry_the_filing_they_came_from(company_facts):
    facts = parse_company_facts(
        company_facts, concepts={"us-gaap:RevenueFromContractWithCustomerExcludingAssessedTax"}
    )
    assert {f.concept for f in facts} == {"us-gaap:RevenueFromContractWithCustomerExcludingAssessedTax"}
    assert all(f.accession and f.filed and f.form and f.unit == "USD" for f in facts)


def test_an_entry_without_start_is_an_instant():
    payload = {
        "facts": {
            "us-gaap": {
                "Assets": {
                    "units": {
                        "USD": [
                            {"end": "2024-09-28", "val": 5, "accn": "0000320193-24-000123", "form": "10-K", "filed": "2024-11-01"}
                        ]
                    }
                }
            }
        }
    }
    (fact,) = parse_company_facts(payload)
    assert fact.period.is_instant and fact.period.end == date(2024, 9, 28)
    assert fact.value == 5 and fact.filed == date(2024, 11, 1)


def test_reported_fiscal_years_come_from_annual_reports_only():
    def entry(accession, form, fy):
        return {"start": "2025-02-02", "end": "2026-01-31", "val": 1, "accn": accession, "fy": fy, "fp": "FY",
                "form": form, "filed": "2026-03-20"}

    payload = {"facts": {"us-gaap": {"Revenues": {"units": {"USD": [
        entry("0000056873-26-000010", "10-K", 2025),
        entry("0000056873-26-000020", "10-Q", 2026),
        entry("0000056873-26-000030", "10-K", None),
    ]}}}}}
    assert parse_reported_fiscal_years(payload) == {"0000056873-26-000010": 2025}


def test_the_more_common_fiscal_year_of_an_annual_report_wins():
    def entry(fy):
        return {"end": "2026-01-31", "val": 1, "accn": "A", "fy": fy, "form": "10-K/A", "filed": "2026-03-20"}

    payload = {"facts": {"us-gaap": {"Assets": {"units": {"USD": [entry(2024), entry(2025), entry(2025)]}}}}}
    assert parse_reported_fiscal_years(payload) == {"A": 2025}


def test_duration_facts_keep_their_start(company_facts):
    revenue = parse_company_facts(
        company_facts, concepts={"us-gaap:RevenueFromContractWithCustomerExcludingAssessedTax"}
    )
    assert all(f.period.start is not None for f in revenue)


def test_every_concept_is_returned_when_none_is_requested(company_facts):
    concepts = {f.concept for f in parse_company_facts(company_facts, concepts=None)}
    assert len(concepts) > 1


def test_submissions_without_items_are_malformed(submissions):
    del submissions["filings"]["recent"]["items"]
    with pytest.raises(MalformedPayload, match="submissions.*items"):
        parse_filings(submissions)


def test_columns_of_different_lengths_are_malformed():
    with pytest.raises(MalformedPayload, match="different lengths"):
        parse_filings(columns(form=["8-K", "10-K"]))


@pytest.mark.parametrize("missing", ["absent", None, ""])
def test_fiscal_year_end_must_be_present_and_filled(submissions, missing):
    if missing == "absent":
        payload = submissions
    else:
        payload = submissions | {"fiscalYearEnd": missing}
    with pytest.raises(MalformedPayload, match="submissions.*fiscalYearEnd"):
        parse_company(payload, "AAPL")


def test_fact_without_accession_is_malformed(company_facts):
    entry = company_facts["facts"]["us-gaap"][
        "RevenueFromContractWithCustomerExcludingAssessedTax"
    ]["units"]["USD"][0]
    del entry["accn"]
    with pytest.raises(MalformedPayload, match="company facts.*accn"):
        parse_company_facts(company_facts)


def test_filings_without_recent_are_malformed():
    with pytest.raises(MalformedPayload, match="submissions.*recent"):
        parse_filings({"filings": {"files": []}})


def test_ticker_entry_without_title_is_malformed(tickers):
    del tickers["0"]["title"]
    with pytest.raises(MalformedPayload, match="ticker list.*title"):
        find_company(tickers, "AAPL")


@pytest.mark.parametrize("field", ["filingDate", "reportDate"])
def test_a_filing_with_a_bad_date_is_malformed(field):
    with pytest.raises(MalformedPayload, match="submissions payload has a bad date"):
        parse_filings(columns(**{field: ["02/05/2024"]}))


@pytest.mark.parametrize("field", ["start", "end", "filed"])
def test_a_fact_with_a_bad_date_is_malformed(field):
    entry = {"start": "2023-10-01", "end": "2024-09-28", "val": 5, "accn": "a", "form": "10-K", "filed": "2024-11-01"}
    entry[field] = "28 Sep 2024"
    payload = {"facts": {"us-gaap": {"Revenues": {"units": {"USD": [entry]}}}}}
    with pytest.raises(MalformedPayload, match="company facts payload has a bad date"):
        parse_company_facts(payload)
