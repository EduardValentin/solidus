from datetime import date

from lxml import etree

from research_data.domain.records import InstanceFact, Period
from research_data.parse.sec_json import MalformedPayload

XBRLI = "http://www.xbrl.org/2003/instance"
XBRLDI = "http://xbrl.org/2006/xbrldi"
XSI = "http://www.w3.org/2001/XMLSchema-instance"


def parse_xml(xml: bytes) -> etree._Element:
    parser = etree.XMLParser(resolve_entities=False, no_network=True)
    try:
        return etree.fromstring(xml, parser)
    except etree.XMLSyntaxError as error:
        raise MalformedPayload(f"filing payload is not valid XML: {error}") from error


def _local(name: str) -> str:
    return name.rpartition(":")[2]


def _read_units(root: etree._Element) -> dict[str, str]:
    units = {}
    for unit in root.iter(f"{{{XBRLI}}}unit"):
        numerator = unit.findall(f".//{{{XBRLI}}}unitNumerator/{{{XBRLI}}}measure")
        denominator = unit.findall(f".//{{{XBRLI}}}unitDenominator/{{{XBRLI}}}measure")
        measures = numerator + denominator if numerator else unit.findall(f"{{{XBRLI}}}measure")
        units[unit.get("id")] = "/".join(_local(m.text.strip()) for m in measures)
    return units


def _read_contexts(root: etree._Element) -> dict[str, tuple[Period, tuple[tuple[str, str], ...]]]:
    contexts = {}
    for context in root.iter(f"{{{XBRLI}}}context"):
        if context.find(f".//{{{XBRLDI}}}typedMember") is not None:
            continue
        period = context.find(f"{{{XBRLI}}}period")
        instant = period.findtext(f"{{{XBRLI}}}instant")
        if instant:
            parsed = Period(None, date.fromisoformat(instant.strip()))
        else:
            parsed = Period(
                date.fromisoformat(period.findtext(f"{{{XBRLI}}}startDate").strip()),
                date.fromisoformat(period.findtext(f"{{{XBRLI}}}endDate").strip()),
            )
        dimensions = sorted(
            (m.get("dimension"), m.text.strip()) for m in context.iter(f"{{{XBRLDI}}}explicitMember")
        )
        contexts[context.get("id")] = (parsed, tuple(dimensions))
    return contexts


def parse_instance(xml: bytes) -> list[InstanceFact]:
    root = parse_xml(xml)
    units = _read_units(root)
    contexts = _read_contexts(root)
    facts = []
    for element in root:
        if not isinstance(element.tag, str) or element.get("contextRef") is None:
            continue
        unit = units.get(element.get("unitRef"))
        context = contexts.get(element.get("contextRef"))
        if unit is None or context is None or element.get(f"{{{XSI}}}nil") == "true":
            continue
        try:
            value = float(element.text)
        except (TypeError, ValueError):
            continue
        period, dimensions = context
        concept = f"{element.prefix}:{etree.QName(element).localname}"
        facts.append(InstanceFact(concept, unit, period, value, dimensions))
    return facts
