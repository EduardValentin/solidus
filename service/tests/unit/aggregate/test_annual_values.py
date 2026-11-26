from datetime import date

import pytest

from research_data.aggregate.annual import AnnualFacts
from research_data.aggregate.annual_values import AnnualValues
from research_data.aggregate.filed_statements import FiledStatements
from research_data.domain.records import Fact, FiledRow, Period

CARRIED = "us-gaap:OtherLiabilitiesCurrent"
OWN = "acme:UnredeemedGiftCardLiability"


def year_end(fiscal_year: int) -> date:
    return date(fiscal_year, 12, 31)


def annual_fact(concept: str, fiscal_year: int, amount: float, instant: bool = False) -> Fact:
    period = Period(None if instant else date(fiscal_year, 1, 1), year_end(fiscal_year))
    return Fact(concept, "USD", period, amount, f"A-{fiscal_year}", "10-K", date(fiscal_year + 1, 2, 15))


def annual_facts(*extra: Fact) -> AnnualFacts:
    revenue = [annual_fact("us-gaap:Revenues", year, 100.0 * year) for year in (2023, 2024, 2025)]
    return AnnualFacts([*revenue, *extra], years=10)


def balance_sheet(*shown: tuple[str, int, float]) -> FiledStatements:
    rows = [
        FiledRow("balance", position, 1, concept, concept, False, Period(None, year_end(fiscal_year)), amount)
        for position, (concept, fiscal_year, amount) in enumerate(shown)
    ]
    return FiledStatements({"balance": rows}, {}, False)


def test_a_tag_company_facts_carry_is_read_from_company_facts_only():
    annual = annual_facts(annual_fact(CARRIED, 2025, 40.0, instant=True))
    filed = {2024: balance_sheet((CARRIED, 2024, 35.0)), 2025: balance_sheet((CARRIED, 2025, 41.0))}
    values = AnnualValues(annual, filed)
    assert values.values(CARRIED) == {2025: 40.0}
    assert not values.from_filed_statement(CARRIED)


def test_a_companys_own_tag_takes_its_amount_from_the_filed_statement():
    filed = {2024: balance_sheet((OWN, 2024, 20.0)), 2025: balance_sheet((OWN, 2025, 30.0))}
    values = AnnualValues(annual_facts(), filed)
    assert values.values(OWN) == {2024: 20.0, 2025: 30.0}
    assert values.from_filed_statement(OWN)


def test_the_latest_annual_report_showing_the_period_wins():
    filed = {
        2024: balance_sheet((OWN, 2024, 20.0)),
        2025: balance_sheet((OWN, 2025, 30.0), (OWN, 2024, 21.0)),
    }
    assert AnnualValues(annual_facts(), filed).values(OWN) == {2024: 21.0, 2025: 30.0}


def test_a_year_no_filed_statement_shows_stays_missing():
    own_income = "acme:LicensingRevenue"
    rows = [
        FiledRow("income", position, 1, own_income, "Licensing revenue", False,
                 Period(date(fiscal_year, 1, 1), year_end(fiscal_year)), amount)
        for position, (fiscal_year, amount) in enumerate(((2025, 12.0), (2024, 10.0)))
    ]
    filed = {2025: FiledStatements({"balance": [], "income": rows}, {}, False)}
    assert AnnualValues(annual_facts(), filed).values(own_income) == {2024: 10.0, 2025: 12.0}


def test_the_values_of_a_concept_cannot_be_changed_by_the_caller():
    values = AnnualValues(annual_facts(), {})
    with pytest.raises(TypeError):
        values.values("us-gaap:Revenues")[2025] = 1.0
