from datetime import date

import pytest

from research_data.domain.records import InsiderTransaction
from research_data.parse.form4 import parse_form4, parse_form4_issuer
from research_data.parse.sec_json import MalformedPayload


def _form4(owners: str, transactions: str) -> bytes:
    return f"<?xml version=\"1.0\"?><ownershipDocument>{owners}{transactions}</ownershipDocument>".encode()


def _owner(name: str, *, director: str = "0", officer_title: str | None = None, ten_percent: str = "0") -> str:
    title = f"<officerTitle>{officer_title}</officerTitle>" if officer_title else ""
    return f"""<reportingOwner>
      <reportingOwnerId><rptOwnerName>{name}</rptOwnerName></reportingOwnerId>
      <reportingOwnerRelationship>
        <isDirector>{director}</isDirector><isOfficer>{"1" if officer_title else "0"}</isOfficer>
        <isTenPercentOwner>{ten_percent}</isTenPercentOwner>{title}
      </reportingOwnerRelationship>
    </reportingOwner>"""


def _txn(code: str, shares: str, price: str | None, acquired: str, when: str) -> str:
    price_value = f"<value>{price}</value>" if price is not None else '<footnoteId id="F1"/>'
    return f"""<nonDerivativeTable><nonDerivativeTransaction>
      <transactionDate><value>{when}</value></transactionDate>
      <transactionCoding><transactionCode>{code}</transactionCode></transactionCoding>
      <transactionAmounts>
        <transactionShares><value>{shares}</value></transactionShares>
        <transactionPricePerShare>{price_value}</transactionPricePerShare>
        <transactionAcquiredDisposedCode><value>{acquired}</value></transactionAcquiredDisposedCode>
      </transactionAmounts>
    </nonDerivativeTransaction></nonDerivativeTable>"""


def _derivative(code: str, when: str) -> str:
    return f"""<derivativeTable><derivativeTransaction>
      <transactionDate><value>{when}</value></transactionDate>
      <transactionCoding><transactionCode>{code}</transactionCode></transactionCoding>
    </derivativeTransaction></derivativeTable>"""


def test_only_open_market_trades_are_flagged(form4_xml):
    codes = {t.code: t.open_market for t in parse_form4(form4_xml)}
    assert codes["P"] is True and codes["S"] is True and codes["A"] is False and codes["F"] is False


def test_a_recorded_form_reads_every_common_stock_transaction(form4_xml):
    role = "Director, Officer: Chief Financial Officer"
    assert parse_form4(form4_xml) == [
        InsiderTransaction("Doe Jane", role, date(2026, 2, 27), "P", "acquired", 1000.0, 50.25, True),
        InsiderTransaction("Doe Jane", role, date(2026, 2, 27), "S", "disposed", 400.0, 51.0, True),
        InsiderTransaction("Doe Jane", role, date(2026, 2, 26), "A", "acquired", 9000.0, None, False),
        InsiderTransaction("Doe Jane", role, date(2026, 2, 26), "F", "disposed", 3100.0, 49.8, False),
    ]


def test_a_sale_has_positive_shares_and_is_disposed():
    [sale] = parse_form4(_form4(_owner("Seller Sam"), _txn("S", "800", "70", "D", "2026-03-01")))
    assert sale.shares == 800 and sale.direction == "disposed"


def test_a_purchase_is_acquired():
    [purchase] = parse_form4(_form4(_owner("Buyer Betty"), _txn("P", "1000", "50", "A", "2026-03-01")))
    assert purchase.shares == 1000 and purchase.direction == "acquired"


def test_an_unknown_acquired_or_disposed_code_is_reported():
    with pytest.raises(MalformedPayload):
        parse_form4(_form4(_owner("Someone"), _txn("P", "10", "1", "X", "2026-03-01")))


def test_tax_withholding_is_a_disposal_but_not_an_open_market_sale():
    [withheld] = parse_form4(_form4(_owner("Vester Vic"), _txn("F", "400", "60", "D", "2026-03-01")))
    assert withheld.shares == 400 and withheld.direction == "disposed" and withheld.open_market is False


def test_the_issuer_is_read_as_a_ten_digit_identifier(form4_xml):
    assert parse_form4_issuer(form4_xml) == "0000000002"
    assert parse_form4_issuer(_form4("<issuer><issuerCik>320187</issuerCik></issuer>", "")) == "0000320187"


def test_a_form_without_an_issuer_identifier_is_reported():
    with pytest.raises(MalformedPayload):
        parse_form4_issuer(_form4(_owner("Someone"), ""))


def test_roles_are_joined_and_a_ten_percent_owner_is_named():
    owner = _owner("Big Holder", director="true", officer_title="Chairman", ten_percent="1")
    [trade] = parse_form4(_form4(owner, _txn("S", "500", "100", "D", "2026-01-15")))
    assert trade.role == "Director, Officer: Chairman, 10% owner"


def test_joint_filers_are_named_together():
    owners = _owner("First Fund", ten_percent="1") + _owner("Second Fund", ten_percent="1")
    [trade] = parse_form4(_form4(owners, _txn("P", "100", "90", "A", "2026-02-02")))
    assert trade.insider == "First Fund & Second Fund" and trade.role == "10% owner"


def test_a_filing_without_common_stock_transactions_has_none():
    assert parse_form4(_form4(_owner("Derivative Only", director="1"), "")) == []


def test_derivative_transactions_carry_no_shares():
    xml = _form4(_owner("Exercise Ed"), _txn("M", "500", "20", "A", "2026-03-01") + _derivative("M", "2026-03-01"))
    assert [(t.code, t.shares) for t in parse_form4(xml)] == [("M", 500.0)]


def test_a_malformed_filing_is_reported():
    with pytest.raises(MalformedPayload):
        parse_form4(b"<not-xml")


def test_a_transaction_without_a_share_count_is_reported():
    xml = _form4(_owner("Someone"), _txn("P", "", "10", "A", "2026-03-01"))
    with pytest.raises(MalformedPayload):
        parse_form4(xml)
