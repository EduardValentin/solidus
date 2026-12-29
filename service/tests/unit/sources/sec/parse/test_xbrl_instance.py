from datetime import date

import pytest

from solidus.kernel.errors import MalformedPayload
from solidus.kernel.records import Period
from solidus.sources.sec.parse.xbrl_instance import inline_labels, parse_instance

HEAD = ('<xbrl xmlns="http://www.xbrl.org/2003/instance" xmlns:xbrldi="http://xbrl.org/2006/xbrldi" '
        'xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance" xmlns:us-gaap="http://fasb.org/us-gaap/2025" '
        'xmlns:iso4217="http://www.xbrl.org/2003/iso4217" xmlns:xbrli="http://www.xbrl.org/2003/instance">')
UNITS = ('<unit id="usd"><measure>iso4217:USD</measure></unit>'
         '<unit id="eps"><divide><unitNumerator><measure>iso4217:USD</measure></unitNumerator>'
         '<unitDenominator><measure>xbrli:shares</measure></unitDenominator></divide></unit>')
CONTEXTS = ('<context id="d"><entity><identifier scheme="s">1</identifier></entity>'
            '<period><startDate>2025-01-01</startDate><endDate>2025-12-31</endDate></period></context>'
            '<context id="typed"><entity><identifier scheme="s">1</identifier><segment>'
            '<xbrldi:typedMember dimension="us-gaap:Axis"><x>1</x></xbrldi:typedMember></segment></entity>'
            '<period><instant>2025-12-31</instant></period></context>')


def _doc(*facts: str) -> bytes:
    return (HEAD + CONTEXTS + UNITS + "".join(facts) + "</xbrl>").encode()


def test_consolidated_and_dimensional_facts_are_told_apart(mini_instance):
    facts = parse_instance(mini_instance)
    revenue_2025 = [f for f in facts if f.concept == "us-gaap:Revenues" and f.period.end == date(2025, 12, 31)]
    assert sorted(f.value for f in revenue_2025 if not f.dimensions) == [1000.0]
    assert {f.dimensions for f in revenue_2025 if f.dimensions} == {
        (("us-gaap:StatementBusinessSegmentsAxis", "mini:NorthMember"),),
        (("us-gaap:StatementBusinessSegmentsAxis", "mini:SouthMember"),)}
    assert all(f.concept != "dei:EntityRegistrantName" for f in facts)


def test_company_tags_keep_their_own_prefix(mini_instance):
    assert any(f.concept == "mini:TreasuryBillsCurrent" and f.value == 200.0 for f in parse_instance(mini_instance))


def test_a_per_share_unit_maps_to_usd_per_share():
    [fact] = parse_instance(_doc('<us-gaap:EarningsPerShareBasic contextRef="d" unitRef="eps">1.5</us-gaap:EarningsPerShareBasic>'))
    assert (fact.unit, fact.value) == ("USD/shares", 1.5)


def test_a_dollar_unit_maps_to_usd():
    [fact] = parse_instance(_doc('<us-gaap:Revenues contextRef="d" unitRef="usd">5</us-gaap:Revenues>'))
    assert fact.unit == "USD"


def test_nil_typed_member_and_unitless_facts_are_skipped():
    facts = parse_instance(_doc(
        '<us-gaap:Revenues contextRef="typed" unitRef="usd">7</us-gaap:Revenues>',
        '<us-gaap:Revenues contextRef="d">8</us-gaap:Revenues>',
        '<us-gaap:Revenues contextRef="d" unitRef="usd">text</us-gaap:Revenues>',
        '<us-gaap:Revenues contextRef="d" unitRef="usd">9</us-gaap:Revenues>'))
    assert [f.value for f in facts] == [9.0]


def test_a_duration_fact_carries_start_and_end():
    [fact] = parse_instance(_doc('<us-gaap:Revenues contextRef="d" unitRef="usd">5</us-gaap:Revenues>'))
    assert (fact.period.start, fact.period.end) == (date(2025, 1, 1), date(2025, 12, 31))


def test_an_instant_fact_has_no_start(mini_instance):
    balance = [f for f in parse_instance(mini_instance) if f.concept == "us-gaap:Assets"]
    assert {(f.period.start, f.period.end) for f in balance} == {(None, date(2025, 12, 31)), (None, date(2024, 12, 31))}


def test_unparseable_xml_is_reported():
    with pytest.raises(MalformedPayload):
        parse_instance(b"<xbrl")


def test_a_nil_fact_is_skipped_even_when_it_carries_a_number():
    facts = parse_instance(_doc(
        '<us-gaap:Revenues contextRef="d" unitRef="usd" xsi:nil="true">6</us-gaap:Revenues>',
        '<us-gaap:Revenues contextRef="d" unitRef="usd">9</us-gaap:Revenues>'))
    assert [f.value for f in facts] == [9.0]


@pytest.mark.parametrize("context,unit,scale,expected", [
    ("d", "usd", "6", 1234000000), ("typed", "usd", "6", None), ("d", "eps", "6", None),
    ("d", "usd", "unknown", None),
])
def test_inline_table_captions_require_a_consolidated_scaled_currency_fact(context, unit, scale, expected):
    document = _doc(f"""
        <tr xmlns:ix="http://www.xbrl.org/2013/inlineXBRL">
          <td>Acquisitions, <span>net of cash acquired</span></td>
          <td><ix:nonFraction name="ex:Purchases" contextRef="{context}" unitRef="{unit}" scale="{scale}">
              1,234</ix:nonFraction></td>
        </tr>""")

    result = inline_labels(document, {"ex:Purchases"})

    period = Period(date(2025, 1, 1), date(2025, 12, 31))
    assert result == ({} if expected is None else {("ex:Purchases", period, expected): "Acquisitions, net of cash acquired"})
