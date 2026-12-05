import pytest

from solidus.kernel.records import CalculationArc
from solidus.kernel.errors import MalformedPayload
from solidus.sources.sec.parse.xbrl_linkbases import (
    parse_calculation,
    parse_label_roles,
    parse_labels,
    parse_presentation,
)

ANY_ROLE = "any-role"


def normalised(arcs):
    return [CalculationArc(ANY_ROLE, a.parent, a.child, a.weight) for a in arcs]


NESTED = b"""<link:linkbase xmlns:link="http://www.xbrl.org/2003/linkbase" xmlns:xlink="http://www.w3.org/1999/xlink">
<link:presentationLink xlink:role="http://x/role/BALANCE" xlink:type="extended">
<link:loc xlink:type="locator" xlink:label="r" xlink:href="a.xsd#us-gaap_RootAbstract"/>
<link:loc xlink:type="locator" xlink:label="g" xlink:href="a.xsd#us-gaap_AssetsAbstract"/>
<link:loc xlink:type="locator" xlink:label="c" xlink:href="a.xsd#us-gaap_Cash"/>
<link:loc xlink:type="locator" xlink:label="l" xlink:href="a.xsd#us-gaap_Liabilities"/>
<link:presentationArc order="2" xlink:arcrole="http://www.xbrl.org/2003/arcrole/parent-child" xlink:from="r" xlink:to="l" xlink:type="arc"/>
<link:presentationArc order="1" xlink:arcrole="http://www.xbrl.org/2003/arcrole/parent-child" xlink:from="r" xlink:to="g" xlink:type="arc"/>
<link:presentationArc order="1" xlink:arcrole="http://www.xbrl.org/2003/arcrole/parent-child" xlink:from="g" xlink:to="c" xlink:type="arc"/>
</link:presentationLink></link:linkbase>"""


def test_presentation_keeps_the_companys_order_and_labels(mini_pre, mini_labels):
    rows = [r for r in parse_presentation(mini_pre, mini_labels) if "INCOME" in r.role.upper()]
    assert [r.label for r in rows][1:4] == ["Revenues", "Cost of sales", "Gross profit"]


def test_presentation_numbers_nested_rows_in_display_order():
    rows = parse_presentation(NESTED, {"us-gaap:Cash": "Cash"})
    assert [(r.position, r.depth, r.concept, r.label) for r in rows] == [
        (0, 0, "us-gaap:RootAbstract", "us-gaap:RootAbstract"),
        (1, 1, "us-gaap:AssetsAbstract", "us-gaap:AssetsAbstract"),
        (2, 2, "us-gaap:Cash", "Cash"),
        (3, 1, "us-gaap:Liabilities", "us-gaap:Liabilities")]


def test_presentation_roots_are_the_statement_abstracts(mini_pre, mini_labels):
    rows = parse_presentation(mini_pre, mini_labels)
    assert {r.concept for r in rows if r.depth == 0} == {
        "us-gaap:IncomeStatementAbstract", "us-gaap:StatementOfFinancialPositionAbstract"}


def test_calculation_arcs_name_parent_child_and_weight(mini_cal):
    arcs = parse_calculation(mini_cal)
    assert CalculationArc(ANY_ROLE, "us-gaap:Assets", "us-gaap:AssetsCurrent", 1.0) in normalised(arcs)


def test_labels_use_only_the_standard_label(mini_labels):
    assert mini_labels["us-gaap:Revenues"] == "Revenues"
    assert mini_labels["mini:NorthMember"] == "North"


def test_calculation_arcs_carry_their_role_and_the_fixture_has_all_of_them(mini_cal):
    arcs = parse_calculation(mini_cal)
    assert len(arcs) == 10
    assert {a.role for a in arcs} == {"http://example.com/role/BALANCESHEETS"}


def test_calculation_weight_can_be_negative():
    xml = b"""<link:linkbase xmlns:link="http://www.xbrl.org/2003/linkbase" xmlns:xlink="http://www.w3.org/1999/xlink">
<link:calculationLink xlink:role="http://x/role/INCOME" xlink:type="extended">
<link:loc xlink:type="locator" xlink:label="p" xlink:href="a.xsd#us-gaap_GrossProfit"/>
<link:loc xlink:type="locator" xlink:label="c" xlink:href="a.xsd#us-gaap_CostOfRevenue"/>
<link:calculationArc weight="-1" order="1" xlink:arcrole="http://www.xbrl.org/2003/arcrole/summation-item" xlink:from="p" xlink:to="c" xlink:type="arc"/>
</link:calculationLink></link:linkbase>"""
    assert parse_calculation(xml) == [CalculationArc("http://x/role/INCOME", "us-gaap:GrossProfit", "us-gaap:CostOfRevenue", -1.0)]


PREFERRED_PRE = b"""<?xml version="1.0"?>
<link:linkbase xmlns:link="http://www.xbrl.org/2003/linkbase" xmlns:xlink="http://www.w3.org/1999/xlink">
  <link:presentationLink xlink:role="http://example.com/role/R" xlink:type="extended">
    <link:loc xlink:type="locator" xlink:label="r" xlink:href="x.xsd#us-gaap_IncomeStatementAbstract"/>
    <link:loc xlink:type="locator" xlink:label="a" xlink:href="x.xsd#us-gaap_Revenues"/>
    <link:loc xlink:type="locator" xlink:label="b" xlink:href="x.xsd#us-gaap_CostOfRevenue"/>
    <link:loc xlink:type="locator" xlink:label="c" xlink:href="x.xsd#us-gaap_GrossProfit"/>
    <link:presentationArc order="1" xlink:from="r" xlink:to="a" xlink:type="arc" preferredLabel="http://www.xbrl.org/2003/role/terseLabel"/>
    <link:presentationArc order="2" xlink:from="r" xlink:to="b" xlink:type="arc" preferredLabel="http://www.xbrl.org/2009/role/negatedLabel"/>
    <link:presentationArc order="3" xlink:from="r" xlink:to="c" xlink:type="arc"/>
  </link:presentationLink>
</link:linkbase>"""

PREFERRED_LAB = b"""<?xml version="1.0"?>
<link:linkbase xmlns:link="http://www.xbrl.org/2003/linkbase" xmlns:xlink="http://www.w3.org/1999/xlink">
  <link:labelLink xlink:role="http://www.xbrl.org/2003/role/link" xlink:type="extended">
    <link:loc xlink:type="locator" xlink:label="a" xlink:href="x.xsd#us-gaap_Revenues"/>
    <link:label xlink:label="a1" xlink:role="http://www.xbrl.org/2003/role/label" xlink:type="resource">Revenue from Contract</link:label>
    <link:label xlink:label="a2" xlink:role="http://www.xbrl.org/2003/role/terseLabel" xlink:type="resource">Revenues</link:label>
    <link:labelArc xlink:from="a" xlink:to="a1" xlink:type="arc"/>
    <link:labelArc xlink:from="a" xlink:to="a2" xlink:type="arc"/>
    <link:loc xlink:type="locator" xlink:label="b" xlink:href="x.xsd#us-gaap_CostOfRevenue"/>
    <link:label xlink:label="b1" xlink:role="http://www.xbrl.org/2003/role/label" xlink:type="resource">Cost of revenue</link:label>
    <link:label xlink:label="b2" xlink:role="http://www.xbrl.org/2009/role/negatedLabel" xlink:type="resource">Cost of sales (negated)</link:label>
    <link:labelArc xlink:from="b" xlink:to="b1" xlink:type="arc"/>
    <link:labelArc xlink:from="b" xlink:to="b2" xlink:type="arc"/>
    <link:loc xlink:type="locator" xlink:label="c" xlink:href="x.xsd#us-gaap_GrossProfit"/>
    <link:label xlink:label="c1" xlink:role="http://www.xbrl.org/2003/role/label" xlink:type="resource">Gross profit</link:label>
    <link:labelArc xlink:from="c" xlink:to="c1" xlink:type="arc"/>
  </link:labelLink>
</link:linkbase>"""


def test_label_roles_are_keyed_by_the_last_path_segment():
    roles = parse_label_roles(PREFERRED_LAB)
    assert roles["us-gaap:Revenues"] == {"label": "Revenue from Contract", "terseLabel": "Revenues"}
    assert roles["us-gaap:CostOfRevenue"]["negatedLabel"] == "Cost of sales (negated)"


def test_rows_use_the_preferred_label_role():
    rows = parse_presentation(PREFERRED_PRE, parse_labels(PREFERRED_LAB), parse_label_roles(PREFERRED_LAB))
    by_concept = {r.concept: r for r in rows}
    assert (by_concept["us-gaap:Revenues"].label, by_concept["us-gaap:Revenues"].negated) == ("Revenues", False)
    assert (by_concept["us-gaap:CostOfRevenue"].label, by_concept["us-gaap:CostOfRevenue"].negated) == ("Cost of sales (negated)", True)
    assert (by_concept["us-gaap:GrossProfit"].label, by_concept["us-gaap:GrossProfit"].negated) == ("Gross profit", False)


SHARED_LAB = b"""<?xml version="1.0"?>
<link:linkbase xmlns:link="http://www.xbrl.org/2003/linkbase" xmlns:xlink="http://www.w3.org/1999/xlink">
  <link:labelLink xlink:role="http://www.xbrl.org/2003/role/link" xlink:type="extended">
    <link:loc xlink:type="locator" xlink:label="loc_us-gaap_Revenues" xlink:href="x.xsd#us-gaap_Revenues"/>
    <link:label xlink:label="lab_us-gaap_Revenues" xlink:role="http://www.xbrl.org/2003/role/label" xlink:type="resource">Revenue from Contract with Customer, Excluding Assessed Tax</link:label>
    <link:label xlink:label="lab_us-gaap_Revenues" xlink:role="http://www.xbrl.org/2003/role/verboseLabel" xlink:type="resource">Revenues</link:label>
    <link:label xlink:label="lab_us-gaap_Revenues" xlink:role="http://www.xbrl.org/2003/role/terseLabel" xlink:type="resource">Revenues</link:label>
    <link:labelArc xlink:arcrole="http://www.xbrl.org/2003/arcrole/concept-label" xlink:from="loc_us-gaap_Revenues" xlink:to="lab_us-gaap_Revenues" xlink:type="arc"/>
  </link:labelLink>
</link:linkbase>"""

SHARED_PRE = b"""<?xml version="1.0"?>
<link:linkbase xmlns:link="http://www.xbrl.org/2003/linkbase" xmlns:xlink="http://www.w3.org/1999/xlink">
  <link:presentationLink xlink:role="http://example.com/role/R" xlink:type="extended">
    <link:loc xlink:type="locator" xlink:label="r" xlink:href="x.xsd#us-gaap_IncomeStatementAbstract"/>
    <link:loc xlink:type="locator" xlink:label="a" xlink:href="x.xsd#us-gaap_Revenues"/>
    <link:presentationArc order="1" xlink:from="r" xlink:to="a" xlink:type="arc" preferredLabel="http://www.xbrl.org/2003/role/verboseLabel"/>
  </link:presentationLink>
</link:linkbase>"""


def test_every_role_sharing_one_link_label_is_kept():
    assert parse_label_roles(SHARED_LAB) == {"us-gaap:Revenues": {
        "verboseLabel": "Revenues", "terseLabel": "Revenues",
        "label": "Revenue from Contract with Customer, Excluding Assessed Tax"}}


def test_the_standard_label_is_found_even_when_listed_first():
    assert parse_labels(SHARED_LAB) == {"us-gaap:Revenues": "Revenue from Contract with Customer, Excluding Assessed Tax"}


def test_a_preferred_verbose_label_becomes_the_row_label():
    rows = parse_presentation(SHARED_PRE, parse_labels(SHARED_LAB), parse_label_roles(SHARED_LAB))
    assert rows[1].label == "Revenues"


def _calculation(arc_attributes: str, to: str = "c") -> bytes:
    return f"""<link:linkbase xmlns:link="http://www.xbrl.org/2003/linkbase" xmlns:xlink="http://www.w3.org/1999/xlink">
<link:calculationLink xlink:role="http://x/role/INCOME" xlink:type="extended">
<link:loc xlink:type="locator" xlink:label="p" xlink:href="a.xsd#us-gaap_GrossProfit"/>
<link:loc xlink:type="locator" xlink:label="c" xlink:href="a.xsd#us-gaap_CostOfRevenue"/>
<link:calculationArc {arc_attributes} xlink:from="p" xlink:to="{to}" xlink:type="arc"/>
</link:calculationLink></link:linkbase>""".encode()


@pytest.mark.parametrize("xml, problem", [
    (_calculation('weight="1" order="1"', to="missing"), "unknown locator missing"),
    (_calculation('order="1"'), "missing or non-numeric weight"),
    (_calculation('weight="one" order="1"'), "missing or non-numeric weight"),
    (_calculation('weight="1" order="first"'), "missing or non-numeric order"),
])
def test_a_broken_calculation_arc_is_malformed(xml, problem):
    with pytest.raises(MalformedPayload, match=f"^filing payload has an? {problem}$"):
        parse_calculation(xml)


def test_a_presentation_arc_to_an_unknown_locator_is_malformed():
    xml = PREFERRED_PRE.replace(b'xlink:to="c"', b'xlink:to="gone"')
    with pytest.raises(MalformedPayload, match="unknown locator gone"):
        parse_presentation(xml, {})


def test_a_presentation_arc_with_a_non_numeric_order_is_malformed():
    with pytest.raises(MalformedPayload, match="non-numeric order"):
        parse_presentation(PREFERRED_PRE.replace(b'order="2"', b'order="second"'), {})


@pytest.mark.parametrize("parse", [parse_labels, parse_label_roles])
def test_a_label_arc_from_an_unknown_locator_is_malformed(parse):
    xml = PREFERRED_LAB.replace(b'xlink:from="c"', b'xlink:from="gone"')
    with pytest.raises(MalformedPayload, match="unknown locator gone"):
        parse(xml)


EMBEDDED_SCHEMA = b"""<?xml version="1.0"?>
<xsd:schema xmlns:xsd="http://www.w3.org/2001/XMLSchema" xmlns:link="http://www.xbrl.org/2003/linkbase"
    xmlns:xlink="http://www.w3.org/1999/xlink" targetNamespace="http://x/2026">
  <xsd:annotation>
    <xsd:appinfo>
      <link:linkbase>
        <link:presentationLink xlink:role="http://x/role/INCOME" xlink:type="extended">
          <link:loc xlink:type="locator" xlink:label="r" xlink:href="https://xbrl.fasb.org/us-gaap.xsd#us-gaap_IncomeStatementAbstract"/>
          <link:loc xlink:type="locator" xlink:label="g" xlink:href="https://xbrl.fasb.org/us-gaap.xsd#us-gaap_GrossProfit"/>
          <link:presentationArc order="1" xlink:arcrole="http://www.xbrl.org/2003/arcrole/parent-child" xlink:from="r" xlink:to="g" xlink:type="arc"/>
        </link:presentationLink>
      </link:linkbase>
      <link:linkbase>
        <link:calculationLink xlink:role="http://x/role/INCOME" xlink:type="extended">
          <link:loc xlink:type="locator" xlink:label="p" xlink:href="https://xbrl.fasb.org/us-gaap.xsd#us-gaap_GrossProfit"/>
          <link:loc xlink:type="locator" xlink:label="c" xlink:href="https://xbrl.fasb.org/us-gaap.xsd#us-gaap_CostOfRevenue"/>
          <link:calculationArc weight="-1" order="1" xlink:arcrole="http://www.xbrl.org/2003/arcrole/summation-item" xlink:from="p" xlink:to="c" xlink:type="arc"/>
        </link:calculationLink>
      </link:linkbase>
      <link:linkbase>
        <link:labelLink xlink:role="http://www.xbrl.org/2003/role/link" xlink:type="extended">
          <link:loc xlink:type="locator" xlink:label="g" xlink:href="https://xbrl.fasb.org/us-gaap.xsd#us-gaap_GrossProfit"/>
          <link:label xlink:label="g1" xlink:role="http://www.xbrl.org/2003/role/label" xlink:type="resource">Gross margin</link:label>
          <link:labelArc xlink:arcrole="http://www.xbrl.org/2003/arcrole/concept-label" xlink:from="g" xlink:to="g1" xlink:type="arc"/>
        </link:labelLink>
      </link:linkbase>
    </xsd:appinfo>
  </xsd:annotation>
</xsd:schema>"""


def test_linkbases_embedded_in_a_schema_file_are_read():
    labels = parse_labels(EMBEDDED_SCHEMA)
    assert labels == {"us-gaap:GrossProfit": "Gross margin"}
    assert parse_label_roles(EMBEDDED_SCHEMA) == {"us-gaap:GrossProfit": {"label": "Gross margin"}}
    rows = parse_presentation(EMBEDDED_SCHEMA, labels, parse_label_roles(EMBEDDED_SCHEMA))
    assert [(r.role, r.depth, r.concept, r.label) for r in rows] == [
        ("http://x/role/INCOME", 0, "us-gaap:IncomeStatementAbstract", "us-gaap:IncomeStatementAbstract"),
        ("http://x/role/INCOME", 1, "us-gaap:GrossProfit", "Gross margin")]
    assert parse_calculation(EMBEDDED_SCHEMA) == [
        CalculationArc("http://x/role/INCOME", "us-gaap:GrossProfit", "us-gaap:CostOfRevenue", -1.0)]
