from collections import defaultdict
from collections.abc import Mapping

from lxml import etree

from research_data.domain.records import CalculationArc, PresentationRow
from research_data.parse.sec_json import MalformedPayload
from research_data.parse.xbrl_instance import parse_xml

LINK = "http://www.xbrl.org/2003/linkbase"
XLINK = "http://www.w3.org/1999/xlink"
STANDARD_LABEL = "http://www.xbrl.org/2003/role/label"


def _attr(element: etree._Element, name: str) -> str | None:
    return element.get(f"{{{XLINK}}}{name}")


def _concept(locator: etree._Element) -> str:
    fragment = _attr(locator, "href").rpartition("#")[2]
    return fragment.replace("_", ":", 1)


def _concepts_by_label(link: etree._Element) -> dict[str, str]:
    return {_attr(loc, "label"): _concept(loc) for loc in link.findall(f"{{{LINK}}}loc")}


def _concept_at(concepts: Mapping[str, str], label: str | None) -> str:
    if label not in concepts:
        raise MalformedPayload(f"filing payload has an unknown locator {label}")
    return concepts[label]


def _number(arc: etree._Element, name: str, default: str | None = None) -> float:
    try:
        return float(arc.get(name, default))
    except (TypeError, ValueError):
        raise MalformedPayload(f"filing payload has a missing or non-numeric {name}") from None


def _children(link: etree._Element, arc_tag: str) -> dict[str, list[tuple[float, str, etree._Element]]]:
    children = defaultdict(list)
    for arc in link.findall(f"{{{LINK}}}{arc_tag}"):
        children[_attr(arc, "from")].append((_number(arc, "order", "0"), _attr(arc, "to"), arc))
    for siblings in children.values():
        siblings.sort(key=lambda sibling: sibling[0])
    return children


def _role_name(uri: str) -> str:
    return uri.rpartition("/")[2]


def parse_presentation(
    xml: bytes,
    labels: Mapping[str, str],
    label_roles: Mapping[str, Mapping[str, str]] | None = None,
) -> list[PresentationRow]:
    label_roles = label_roles or {}
    rows = []
    for link in parse_xml(xml).iter(f"{{{LINK}}}presentationLink"):
        role = _attr(link, "role")
        concepts = _concepts_by_label(link)
        children = _children(link, "presentationArc")
        targets = {to for siblings in children.values() for _, to, _ in siblings}
        position = 0

        def walk(label: str, depth: int, preferred: str | None) -> None:
            nonlocal position
            concept = _concept_at(concepts, label)
            text = label_roles.get(concept, {}).get(preferred) if preferred else None
            rows.append(PresentationRow(
                role, position, depth, concept, text or labels.get(concept, concept),
                negated=bool(preferred) and preferred.startswith("negated"),
            ))
            position += 1
            for _, child, arc in children.get(label, []):
                preferred_uri = arc.get("preferredLabel")
                walk(child, depth + 1, _role_name(preferred_uri) if preferred_uri else None)

        for label in concepts:
            if label in children and label not in targets:
                walk(label, 0, None)
    return rows


def parse_calculation(xml: bytes) -> list[CalculationArc]:
    arcs = []
    for link in parse_xml(xml).iter(f"{{{LINK}}}calculationLink"):
        concepts = _concepts_by_label(link)
        for parent, siblings in _children(link, "calculationArc").items():
            for _, child, arc in siblings:
                arcs.append(CalculationArc(_attr(link, "role"), _concept_at(concepts, parent),
                                           _concept_at(concepts, child), _number(arc, "weight")))
    return arcs


def parse_labels(xml: bytes) -> dict[str, str]:
    labels = {}
    for link in parse_xml(xml).iter(f"{{{LINK}}}labelLink"):
        concepts = _concepts_by_label(link)
        texts = {
            _attr(label, "label"): (label.text or "").strip()
            for label in link.findall(f"{{{LINK}}}label")
            if _attr(label, "role") == STANDARD_LABEL
        }
        for arc in link.findall(f"{{{LINK}}}labelArc"):
            text = texts.get(_attr(arc, "to"))
            if text is not None:
                labels.setdefault(_concept_at(concepts, _attr(arc, "from")), text)
    return labels


def parse_label_roles(xml: bytes) -> dict[str, dict[str, str]]:
    roles: dict[str, dict[str, str]] = {}
    for link in parse_xml(xml).iter(f"{{{LINK}}}labelLink"):
        concepts = _concepts_by_label(link)
        texts: dict[str, dict[str, str]] = defaultdict(dict)
        for label in link.findall(f"{{{LINK}}}label"):
            texts[_attr(label, "label")].setdefault(_role_name(_attr(label, "role")), (label.text or "").strip())
        for arc in link.findall(f"{{{LINK}}}labelArc"):
            for name, text in texts.get(_attr(arc, "to"), {}).items():
                roles.setdefault(_concept_at(concepts, _attr(arc, "from")), {}).setdefault(name, text)
    return roles
