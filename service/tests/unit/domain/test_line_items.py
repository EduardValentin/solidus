from research_data.domain import expressions
from research_data.domain.line_items import IDENTITIES, REGISTRY


def test_operating_income_never_falls_back_to_pretax_income():
    assert REGISTRY["operating_income"].defaults == ("us-gaap:OperatingIncomeLoss",)


def test_short_term_investments_covers_the_tags_nike_uses():
    defaults = REGISTRY["short_term_investments"].defaults
    assert "us-gaap:DebtSecuritiesAvailableForSaleExcludingAccruedInterestCurrent" in defaults
    assert "us-gaap:AvailableForSaleSecuritiesCurrent" in defaults


def test_total_liabilities_comes_only_from_the_liabilities_tag():
    assert REGISTRY["total_liabilities"].defaults == ("us-gaap:Liabilities",)


def test_dividends_paid_never_include_dividends_to_minority_holders():
    assert "us-gaap:PaymentsOfDividendsMinorityInterest" not in REGISTRY["dividends_paid"].defaults


def test_every_default_parses_and_every_balance_item_has_a_side():
    for item in REGISTRY.values():
        for default in item.defaults:
            expressions.parse(default)
        if item.statement == "balance" and not item.name.startswith("total_"):
            assert item.balance_side in {"asset", "liability", "equity"}


def test_identities_reference_registered_items():
    names = {i.name for i in IDENTITIES}
    assert names == {"income_bridge", "gross_profit_bridge", "balance_sheet_foots"}


def test_every_line_item_named_in_identities_is_registered():
    for identity in IDENTITIES:
        assert identity.total in REGISTRY
        for _, name in identity.parts:
            assert name in REGISTRY


def test_only_items_companies_routinely_disclose_in_the_notes_may_come_from_the_notes():
    assert {item.name for item in REGISTRY.values() if item.notes_allowed} == {
        "diluted_shares", "sbc", "depreciation_amortization", "interest_expense",
        "research_development", "sales_marketing", "general_admin"}
