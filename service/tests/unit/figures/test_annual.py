from datetime import date, timedelta

import pytest

from solidus.figures.annual import AnnualFacts, filings_to_read
from solidus.figures.fiscal_years import fiscal_year_of, fiscal_year_reference, FiscalYearReference
from solidus.kernel.records import Fact, Filing, Period

INSTANT_CONCEPTS = {"us-gaap:Assets"}


def annual(concept, fiscal_year, value, filed=None, accession="0001-00-000001", form="10-K", unit="USD"):
    end = date(fiscal_year, 12, 31)
    start = None if concept in INSTANT_CONCEPTS else date(fiscal_year, 1, 1)
    return Fact(concept, unit, Period(start, end), value, accession, form,
                date.fromisoformat(filed) if filed else date(fiscal_year + 1, 2, 15))


def duration(concept, start, end, value, form="10-K", filed=None, accession="0001-00-000001"):
    return Fact(concept, "USD", Period(start, end), value, accession, form,
                filed or end + timedelta(days=45))


def test_later_filed_value_wins_for_a_restated_year():
    facts = [annual("us-gaap:Revenues", 2024, 100.0, filed="2025-02-01", accession="A-2024"),
             annual("us-gaap:Revenues", 2024, 90.0, filed="2026-02-01", accession="A-2025")]
    assert AnnualFacts(facts, years=10).values("us-gaap:Revenues") == {2024: 90.0}


def test_a_53_week_year_keeps_one_label_per_year():
    ends = [date(2022, 12, 31), date(2023, 12, 30), date(2024, 12, 28), date(2026, 1, 3)]
    facts = [duration("us-gaap:Revenues", end - timedelta(days=363), end, 1.0) for end in ends]
    assert sorted(AnnualFacts(facts, years=10).values("us-gaap:Revenues")) == [2022, 2023, 2024, 2025]


def test_quarterly_and_non_annual_report_facts_are_ignored():
    facts = [duration("us-gaap:Revenues", date(2025, 10, 1), date(2025, 12, 31), 25.0, form="10-K"),
             annual("us-gaap:Revenues", 2025, 100.0, form="10-Q"),
             annual("us-gaap:Revenues", 2024, 80.0)]
    assert AnnualFacts(facts, years=10).values("us-gaap:Revenues") == {2024: 80.0}


def test_window_keeps_the_most_recent_years():
    facts = [annual("us-gaap:Assets", year, float(year)) for year in range(2010, 2026)]
    assert AnnualFacts(facts, years=10).fiscal_years == list(range(2016, 2026))


def test_annual_report_accession_is_the_filing_for_that_year():
    facts = [annual("us-gaap:Revenues", 2024, 100.0, filed="2025-02-01", accession="A-2024"),
             annual("us-gaap:Revenues", 2024, 100.0, filed="2026-02-01", accession="A-2025"),
             annual("us-gaap:Revenues", 2025, 120.0, filed="2026-02-01", accession="A-2025")]
    assert AnnualFacts(facts, years=10).annual_report_accessions() == {2024: "A-2024", 2025: "A-2025"}


def test_amended_annual_reports_are_not_the_annual_report_accession():
    facts = [annual("us-gaap:Revenues", 2024, 100.0, filed="2025-02-01", accession="A-2024"),
             annual("us-gaap:Revenues", 2024, 95.0, filed="2025-01-15", accession="A-AMEND", form="10-K/A")]
    annual_facts = AnnualFacts(facts, years=10)
    assert annual_facts.annual_report_accessions() == {2024: "A-2024"}
    assert annual_facts.values("us-gaap:Revenues") == {2024: 100.0}


def test_comparative_year_in_a_later_report_is_credited_to_its_own_year():
    facts = [annual("us-gaap:Revenues", 2025, 120.0, accession="A-2025"),
             duration("us-gaap:Revenues", date(2024, 1, 1), date(2024, 12, 31), 100.0, accession="A-2025")]
    assert AnnualFacts(facts, years=10).values("us-gaap:Revenues") == {2024: 100.0, 2025: 120.0}


def test_period_end_is_the_most_common_end_of_the_years_annual_periods():
    facts = [duration("us-gaap:Revenues", date(2024, 1, 1), date(2024, 12, 31), 1.0),
             duration("us-gaap:NetIncomeLoss", date(2024, 1, 1), date(2024, 12, 31), 1.0),
             duration("us-gaap:Custom", date(2024, 1, 4), date(2025, 1, 3), 1.0),
             annual("us-gaap:Assets", 2024, 5.0)]
    assert AnnualFacts(facts, years=10).period_end(2024) == date(2024, 12, 31)


def test_a_year_without_annual_periods_ends_on_its_most_common_instant():
    facts = [duration("us-gaap:Revenues", date(2023, 12, 31), date(2024, 12, 28), 1.0),
             annual("us-gaap:Assets", 2025, 5.0), annual("dei:Custom", 2025, 5.0),
             Fact("us-gaap:Cash", "USD", Period(None, date(2026, 1, 2)), 1.0, "A", "10-K", date(2026, 2, 1))]
    annual_facts = AnnualFacts(facts, years=10)
    assert annual_facts.period_end(2024) == date(2024, 12, 28)
    assert annual_facts.period_end(2025) == date(2025, 12, 31)


def test_a_stray_instant_after_the_year_end_neither_moves_the_year_nor_counts_for_it():
    stray = Fact("us-gaap:StockholdersEquity", "USD", Period(None, date(2025, 1, 1)), 999.0, "A", "10-K",
                 date(2025, 2, 15))
    facts = [annual("us-gaap:Revenues", 2024, 100.0), annual("us-gaap:Assets", 2024, 5.0),
             Fact("us-gaap:StockholdersEquity", "USD", Period(None, date(2024, 12, 31)), 50.0, "A", "10-K",
                  date(2025, 2, 15)),
             stray]
    annual_facts = AnnualFacts(facts, years=10)
    assert annual_facts.period_end(2024) == date(2024, 12, 31)
    assert annual_facts.values("us-gaap:StockholdersEquity") == {2024: 50.0}


def test_instants_at_the_year_ends_of_a_52_53_week_company_resolve():
    ends = [date(2022, 12, 31), date(2023, 12, 30), date(2024, 12, 28), date(2026, 1, 3)]
    facts = [*(duration("us-gaap:Revenues", end - timedelta(days=363), end, 1.0) for end in ends),
             *(Fact("us-gaap:Assets", "USD", Period(None, end), float(end.year), "A", "10-K", end + timedelta(days=45))
               for end in ends)]
    assert AnnualFacts(facts, years=10).values("us-gaap:Assets") == {2022: 2022.0, 2023: 2023.0, 2024: 2024.0,
                                                                      2025: 2026.0}


def test_period_end_of_an_unknown_year_names_the_year():
    annual_facts = AnnualFacts([annual("us-gaap:Revenues", 2024, 1.0)], years=10)
    with pytest.raises(KeyError, match="2019"):
        annual_facts.period_end(2019)


def test_reference_is_the_latest_annual_year_end_across_taxonomies():
    facts = [annual("us-gaap:Revenues", 2024, 1.0), annual("dei:Custom", 2025, 1.0)]
    assert fiscal_year_reference(facts) == FiscalYearReference(date(2025, 12, 31), 2025)


def test_reference_falls_back_to_the_most_common_instant_month_and_day():
    facts = [annual("us-gaap:Assets", 2023, 1.0), annual("us-gaap:Assets", 2024, 1.0),
             Fact("us-gaap:Assets", "USD", Period(None, date(2025, 6, 30)), 1.0, "A", "10-K", date(2025, 8, 1))]
    assert fiscal_year_reference(facts) == FiscalYearReference(date(2024, 12, 31), 2024)


def test_reference_is_none_without_annual_report_facts():
    assert fiscal_year_reference([annual("us-gaap:Revenues", 2025, 1.0, form="10-Q")]) is None
    assert AnnualFacts([], years=10).fiscal_years == []
    assert AnnualFacts([], years=10).reference is None


def test_fiscal_year_of_labels_a_early_january_year_end_with_the_prior_year():
    reference = FiscalYearReference(date(2021, 12, 31), 2021)
    assert fiscal_year_of(date(2022, 1, 1), reference) == 2021
    assert fiscal_year_of(date(2021, 12, 31), reference) == 2021


def test_fiscal_year_of_counts_whole_years_from_the_reference():
    reference = FiscalYearReference(date(2026, 5, 31), 2026)
    assert fiscal_year_of(date(2026, 5, 31), reference) == 2026
    assert fiscal_year_of(date(2024, 5, 31), reference) == 2024


def test_fiscal_year_of_rejects_interim_dates():
    assert fiscal_year_of(date(2025, 11, 30), FiscalYearReference(date(2025, 12, 31), 2025)) is None


def test_fiscal_year_of_handles_a_leap_day_reference_in_a_non_leap_year():
    reference = FiscalYearReference(date(2024, 2, 29), 2024)
    assert fiscal_year_of(date(2023, 2, 28), reference) == 2023
    assert fiscal_year_of(date(2024, 2, 29), reference) == 2024


def test_a_concept_is_read_in_the_unit_of_its_latest_year_only():
    facts = [annual("us-gaap:Revenues", 2022, 70.0, unit="EUR"),
             annual("us-gaap:Revenues", 2023, 80.0),
             annual("us-gaap:Revenues", 2024, 90.0)]
    assert AnnualFacts(facts, years=10).values("us-gaap:Revenues") == {2023: 80.0, 2024: 90.0}


def test_a_later_filed_fact_in_another_unit_does_not_overwrite():
    facts = [annual("us-gaap:Revenues", 2024, 90.0, filed="2025-02-01"),
             annual("us-gaap:Revenues", 2024, 85.0, filed="2026-02-01", unit="EUR"),
             annual("us-gaap:Revenues", 2025, 100.0, filed="2026-02-01")]
    assert AnnualFacts(facts, years=10).values("us-gaap:Revenues") == {2024: 90.0, 2025: 100.0}


KROGER = {"2021-01-30": 2020, "2022-01-29": 2021, "2023-01-28": 2022,
          "2024-02-03": 2024, "2025-02-01": 2025, "2026-01-31": 2025}


def annual_reports(stated: dict[str, int]) -> tuple[list[Fact], dict[str, int]]:
    ends = sorted(date.fromisoformat(end) for end in stated)
    facts: list[Fact] = []
    reported: dict[str, int] = {}
    for previous, end in zip([None, *ends], ends):
        accession = f"A-{end.isoformat()}"
        start = previous + timedelta(days=1) if previous else end - timedelta(days=363)
        filed = end + timedelta(days=45)
        facts.append(duration("us-gaap:Revenues", start, end, 1.0, filed=filed, accession=accession))
        if previous:
            facts.append(duration("us-gaap:Revenues", previous - timedelta(days=363), previous, 1.0, filed=filed,
                                  accession=accession))
        reported[accession] = stated[end.isoformat()]
    return facts, reported


def test_the_latest_year_takes_the_name_most_annual_reports_state():
    facts, reported = annual_reports(KROGER)
    annual_facts = AnnualFacts(facts, years=10, reported_fiscal_years=reported)
    assert annual_facts.fiscal_years == [2020, 2021, 2022, 2023, 2024, 2025]
    assert annual_facts.period_end(2025) == date(2026, 1, 31)
    assert annual_facts.period_end(2023) == date(2024, 2, 3)


def test_an_early_january_year_end_takes_the_name_the_company_states_not_the_calendar_fallback():
    facts, reported = annual_reports({"2025-01-03": 2025, "2026-01-02": 2026})
    annual_facts = AnnualFacts(facts, years=10, reported_fiscal_years=reported)
    assert annual_facts.fiscal_years == [2025, 2026]
    assert annual_facts.period_end(2026) == date(2026, 1, 2)
    assert AnnualFacts(facts, years=10).fiscal_years == [2024, 2025]


def test_a_tie_follows_the_most_recently_filed_annual_report():
    facts, reported = annual_reports({"2025-02-01": 2024, "2026-01-31": 2026})
    assert fiscal_year_reference(facts[::-1], reported) == FiscalYearReference(date(2026, 1, 31), 2026)
    amended = duration("us-gaap:Revenues", date(2024, 2, 4), date(2025, 2, 1), 1.0, form="10-K/A",
                       filed=date(2026, 6, 1), accession="A-amended")
    reference = fiscal_year_reference([*facts, amended], {"A-2026-01-31": 2026, "A-amended": 2024})
    assert reference == FiscalYearReference(date(2026, 1, 31), 2025)


def test_a_report_ending_away_from_the_fiscal_year_end_does_not_vote():
    facts, reported = annual_reports({"2025-12-31": 2025})
    transition = duration("us-gaap:Revenues", date(2024, 7, 1), date(2025, 6, 30), 1.0, filed=date(2026, 6, 1),
                          accession="A-transition")
    reference = fiscal_year_reference([*facts, transition], {**reported, "A-transition": 2030})
    assert reference == FiscalYearReference(date(2025, 12, 31), 2025)


def test_without_stated_fiscal_years_the_calendar_year_names_the_year():
    def reference_ending(end: date) -> FiscalYearReference | None:
        return fiscal_year_reference([duration("us-gaap:Revenues", end - timedelta(days=363), end, 1.0)])

    assert reference_ending(date(2026, 1, 3)) == FiscalYearReference(date(2026, 1, 3), 2025)
    assert reference_ending(date(2026, 1, 10)) == FiscalYearReference(date(2026, 1, 10), 2025)
    assert reference_ending(date(2026, 1, 31)) == FiscalYearReference(date(2026, 1, 31), 2026)
    reference = reference_ending(date(2026, 5, 31))
    assert reference == FiscalYearReference(date(2026, 5, 31), 2026)
    assert fiscal_year_of(date(2024, 5, 31), reference) == 2024


def filing(accession, form, filed):
    return Filing(accession, form, date.fromisoformat(filed), None, "doc.htm", "")


def two_annual_reports():
    facts = [annual("us-gaap:Revenues", 2024, 100.0, filed="2025-02-01", accession="A-2024"),
             annual("us-gaap:Revenues", 2025, 120.0, filed="2026-02-01", accession="A-2025")]
    return facts, AnnualFacts(facts, years=10)


def test_the_annual_reports_are_read_under_their_own_fiscal_years():
    facts, annual_facts = two_annual_reports()
    assert filings_to_read(annual_facts, facts, []) == {"A-2024": 2024, "A-2025": 2025}


def test_a_quarterly_report_filed_after_the_latest_annual_report_belongs_to_the_next_fiscal_year():
    facts, annual_facts = two_annual_reports()
    filings = [filing("Q-LATE", "10-Q", "2026-05-01"), filing("Q-EARLY", "10-Q", "2025-05-01"),
               filing("K-LATE", "10-K/A", "2026-06-01")]
    assert filings_to_read(annual_facts, facts, filings) == {"A-2024": 2024, "A-2025": 2025, "Q-LATE": 2026}


def test_a_company_without_annual_reports_reads_nothing():
    assert filings_to_read(AnnualFacts([], years=10), [], [filing("Q", "10-Q", "2026-05-01")]) == {}
