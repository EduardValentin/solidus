from dataclasses import replace
from datetime import date

from solidus.kernel.facade import CompanyData, YearEndChange
from solidus.reports.tables.peers import paired_fiscal_year, peer_growth, peer_margins, peer_returns
from solidus.kernel.records import LineItemValue, MetricValue

MILLION = 1_000_000.0


def company(ticker, year_ends, metrics=(), revenue=None):
    values = [LineItemValue("revenue", "FY", year, None, end, (revenue or {}).get(year, MILLION), "resolved", None, "")
              for year, end in year_ends.items()]
    return CompanyData(ticker, f"{ticker} Inc", values, list(metrics))


def metric(name, year, value, not_reported=()):
    return MetricValue(name, "FY", year, None, value, (), tuple(not_reported))


def texts(table):
    return [[cell.text for cell in row] for row in table.rows]


def test_a_peer_is_paired_on_the_closest_period_end_never_on_the_fiscal_year_name():
    assert paired_fiscal_year(date(2026, 5, 31), {2024: date(2025, 2, 2), 2025: date(2026, 2, 1)}) == 2025


def test_on_a_tie_the_later_year_is_paired():
    assert paired_fiscal_year(date(2026, 1, 1), {2025: date(2025, 12, 25), 2026: date(2026, 1, 8)}) == 2026


def test_a_peer_more_than_200_days_away_is_not_paired():
    assert paired_fiscal_year(date(2026, 5, 31), {2024: date(2025, 11, 12)}) == 2024
    assert paired_fiscal_year(date(2026, 5, 31), {2024: date(2025, 11, 11)}) is None
    assert paired_fiscal_year(date(2026, 5, 31), {}) is None


def test_each_column_names_the_company_its_period_end_and_its_own_fiscal_year():
    nike = company("NKE", {2025: date(2025, 5, 31), 2026: date(2026, 5, 31)},
                   [metric("revenue_growth_pct", 2026, 0.2), metric("revenue_growth_pct", 2025, 9.9)])
    lulu = company("LULU", {2024: date(2025, 2, 2), 2025: date(2026, 2, 1)},
                   [metric("revenue_growth_pct", 2025, 7.45), metric("revenue_growth_pct", 2024, 10.0)])
    table = peer_growth(nike, [lulu])

    assert table.columns == ("", "NKE, year ended 31 May 2026 (fiscal 2026)",
                             "LULU, year ended 1 Feb 2026 (fiscal 2025)")
    assert texts(table)[0] == ["Revenue growth against the prior year", "0.2%", "7.5%"]
    assert [r[0] for r in texts(table)] == [
        "Revenue growth against the prior year", "Revenue compound annual growth over 3 years",
        "Revenue compound annual growth over 5 years", "Earnings per diluted share growth against the prior year",
        "Free cash flow growth against the prior year"]
    assert table.title == "Growth beside peers (percent)"


def test_a_peer_without_a_paired_year_shows_dashes():
    nike = company("NKE", {2026: date(2026, 5, 31)}, [metric("gross_margin_pct", 2026, 42.7)])
    far = company("FAR", {2024: date(2024, 12, 31)}, [metric("gross_margin_pct", 2024, 50.0)])
    table = peer_margins(nike, [far])

    assert table.columns[2] == "FAR"
    assert [r[2] for r in texts(table)] == ["—"] * 5
    assert texts(table)[1][1] == "42.7%"
    assert table.notes == ("FAR has no fiscal year ending within 200 days of 31 May 2026.",)


def test_margins_show_revenue_in_millions():
    nike = company("NKE", {2026: date(2026, 5, 31)}, revenue={2026: 46_398 * MILLION})
    table = peer_margins(nike, [])

    assert texts(table)[0][:2] == ["Revenue", "46,398"]
    assert table.title == "Margins beside peers (millions of US dollars and percentages)"


def test_with_no_peers_the_subject_stands_alone():
    nike = company("NKE", {2026: date(2026, 5, 31)},
                   [metric("roic_pct", 2026, 21.0), metric("net_debt_to_ebitda", 2026, -0.4, ("long_term_debt",))])
    table = peer_returns(nike, [])

    assert table.columns == ("", "NKE, year ended 31 May 2026 (fiscal 2026)")
    assert texts(table)[:3] == [
        ["Return on invested capital (operating profit after tax as a share of invested capital)", "21.0%"],
        ["Return on equity (net income as a share of shareholders' equity)", "—"],
        ["Net debt to EBITDA (times)", "-0.40"],
    ]
    assert table.title == "Returns beside peers (percentages and ratios)"
    assert table.notes == ("Net debt to EBITDA counts long-term debt as zero in NKE, "
                           "because the company does not report that line.",)


def test_growth_beside_peers_names_a_peers_change_of_year_end():
    change = YearEndChange(2024, date(2024, 12, 31), 2026, date(2025, 4, 1), date(2026, 3, 31))
    moved = replace(company("UAA", {2024: date(2024, 12, 31), 2026: date(2026, 3, 31)}), year_end_changes=(change,))

    table = peer_growth(company("NKE", {2026: date(2026, 5, 31)}), [moved])

    assert f"UAA: {change.sentence}" in table.notes
