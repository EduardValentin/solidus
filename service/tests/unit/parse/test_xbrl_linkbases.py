from research_data.domain.records import CalculationArc
from research_data.parse.xbrl_linkbases import parse_calculation, parse_labels, parse_presentation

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
