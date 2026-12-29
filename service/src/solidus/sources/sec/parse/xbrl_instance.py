import re
from collections import defaultdict
from datetime import date

from lxml import etree

from solidus.kernel.facade import InstanceFact, MalformedPayload, Period
from solidus.sources.sec.parse.xml import parse_xml

XBRLI = "http://www.xbrl.org/2003/instance"
XBRLDI = "http://xbrl.org/2006/xbrldi"
XSI = "http://www.w3.org/2001/XMLSchema-instance"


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
        precision = element.get("decimals", "")
        decimals = int(precision) if precision.removeprefix("-").isdecimal() and len(precision) < 5 else None
        facts.append(InstanceFact(concept, unit, period, value, dimensions, decimals))
    return facts


def inline_labels(xml: bytes, concepts: set[str]) -> dict[tuple[str, Period, float], str]:
    root = parse_xml(xml)
    try:
        units = _read_units(root)
        contexts = _read_contexts(root)
    except (ValueError, AttributeError) as error:
        raise MalformedPayload("invalid inline filing context or unit") from error
    labels = defaultdict(set)
    for fact in root.iter("{http://www.xbrl.org/2013/inlineXBRL}nonFraction"):
        tag = fact.get("name")
        context = contexts.get(fact.get("contextRef"))
        if tag not in concepts or not context or context[1] or units.get(fact.get("unitRef")) != "USD":
            continue
        row = next(fact.iterancestors("{*}tr"), None)
        cell = row.find("{*}td") if row is not None else None
        if cell is None or fact.get("format", "").split(":")[-1] not in ("", "num-dot-decimal"):
            continue
        text = "".join(fact.itertext()).strip()
        scale = fact.get("scale", "0")
        if not re.fullmatch(r"(?:\d+|\d{1,3}(?:,\d{3})+)(?:\.\d+)?", text) or not re.fullmatch(r"-?\d{1,2}", scale):
            continue
        amount = float(text.replace(",", "") + "e" + scale)
        if fact.get("sign") == "-":
            amount = -amount
        labels[tag, context[0], amount].add(" ".join("".join(cell.itertext()).split()))
    return {key: next(iter(names)) for key, names in labels.items() if len(names) == 1}
