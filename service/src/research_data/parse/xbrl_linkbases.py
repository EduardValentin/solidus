from collections import defaultdict
from collections.abc import Mapping

from lxml import etree

from research_data.domain.records import CalculationArc, PresentationRow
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


def _children(link: etree._Element, arc_tag: str) -> dict[str, list[tuple[float, str, etree._Element]]]:
    children = defaultdict(list)
    for arc in link.findall(f"{{{LINK}}}{arc_tag}"):
        children[_attr(arc, "from")].append((float(arc.get("order", 0)), _attr(arc, "to"), arc))
    for siblings in children.values():
        siblings.sort(key=lambda sibling: sibling[0])
    return children


def parse_presentation(xml: bytes, labels: Mapping[str, str]) -> list[PresentationRow]:
    rows = []
    for link in parse_xml(xml).iter(f"{{{LINK}}}presentationLink"):
        role = _attr(link, "role")
        concepts = _concepts_by_label(link)
        children = _children(link, "presentationArc")
        targets = {to for siblings in children.values() for _, to, _ in siblings}
        position = 0

        def walk(label: str, depth: int) -> None:
            nonlocal position
            concept = concepts[label]
            rows.append(PresentationRow(role, position, depth, concept, labels.get(concept, concept)))
            position += 1
            for _, child, _ in children.get(label, []):
                walk(child, depth + 1)

        for label in concepts:
            if label in children and label not in targets:
                walk(label, 0)
    return rows


def parse_calculation(xml: bytes) -> list[CalculationArc]:
    arcs = []
    for link in parse_xml(xml).iter(f"{{{LINK}}}calculationLink"):
        concepts = _concepts_by_label(link)
        for parent, siblings in _children(link, "calculationArc").items():
            for _, child, arc in siblings:
                arcs.append(CalculationArc(_attr(link, "role"), concepts[parent], concepts[child], float(arc.get("weight"))))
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
                labels.setdefault(concepts[_attr(arc, "from")], text)
    return labels
