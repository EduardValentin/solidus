import re
from collections.abc import Iterable

from solidus.research_items.usecases.research_ports import ResearchPorts

REFERENCE = re.compile(r"\s*\[\[panel:([0-9]+)\]\]\s*")
REFERENCE_OPENING = re.compile(r"\[\[panel:", re.IGNORECASE)


def panel_references(text: str) -> list[tuple[int, str]]:
    found = ((number, REFERENCE.fullmatch(line)) for number, line in enumerate(text.splitlines(), start=1))
    return [(number, match[1]) for number, match in found if match]


def words_in_line(line: str) -> int:
    return 0 if REFERENCE.fullmatch(line) else len(line.split())


def word_count(text: str) -> int:
    return sum(map(words_in_line, text.splitlines()))


def off_page(company: str, panel_id: str) -> str:
    return f"panel {panel_id} is not on {company}'s page; list its panels with company_layout"


def ids_off_page(ports: ResearchPorts, company: str, panel_ids: Iterable[str]) -> set[str]:
    named = set(panel_ids)
    return named - {str(each) for each in ports.panels_of(company)} if named else set()


def misplaced_references(text: str) -> list[str]:
    return [f"line {number}: a panel reference stands alone on its line, written [[panel:<id>]]"
            for number, line in enumerate(text.splitlines(), start=1)
            if REFERENCE_OPENING.search(line) and not REFERENCE.fullmatch(line)]


def unknown_references(ports: ResearchPorts, company: str, text: str) -> list[str]:
    references = panel_references(text)
    unknown = ids_off_page(ports, company, (panel_id for _, panel_id in references))
    return [f"line {number}: {off_page(company, panel_id)}"
            for number, panel_id in references if panel_id in unknown]
