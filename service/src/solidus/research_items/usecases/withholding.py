from collections.abc import Mapping, Sequence
from dataclasses import asdict, replace

from solidus.research_items.ports.facade import Finding, Section
from solidus.research_items.usecases.catalogue import section_entry
from solidus.research_items.usecases.research_ports import ResearchPorts
from solidus.research_items.usecases.saving import checked

NO_KEY_RULE = "review"
OPEN_POINTS = "open_points"


def withhold_sections(ports: ResearchPorts, company: str, keys: Sequence[str],
                      findings: Sequence[str]) -> tuple[str, ...]:
    """Each finding reads `<key>: <line>: <rule>: <text>`, after the reviewer's name when the engine put one."""
    named = _named(keys, findings)
    sections = _sections(ports, company)
    withheld = tuple(key for key in keys if named[key] and key in sections)
    for key in withheld:
        section = sections[key]
        added = tuple(dict.fromkeys([*section.findings, *named[key]]))
        ports.research.save_section(replace(section, status="has_findings", findings=added))
    return withheld


def close_sections(ports: ResearchPorts, company: str, keys: Sequence[str], findings: Sequence[str],
                   points: Sequence[str]) -> tuple[str, ...]:
    """Gives each section no open finding names the state of the service's own check, then keeps the open points.
    Returns the keys still withheld."""
    named = _named(keys, findings)
    sections = _sections(ports, company)
    for key in keys:
        if key in sections and not named[key]:
            section = sections[key]
            status, found = checked(ports, company, section.body, section_entry(key).word_limit)
            ports.research.save_section(replace(section, status=status, findings=found))
    note_open_points(ports, company, keys, points)
    sections = _sections(ports, company)
    return tuple(key for key in keys if key in sections and sections[key].status == "has_findings")


def note_open_points(ports: ResearchPorts, company: str, keys: Sequence[str], points: Sequence[str]) -> None:
    """Keeps the points on their sections, in `fields`, which changes no state."""
    named = _named(keys, points)
    sections = _sections(ports, company)
    for key in keys:
        if key in sections:
            ports.research.save_section(replace(sections[key], fields=_with_points(sections[key].fields, named[key])))


def _with_points(fields: Mapping[str, object], points: Sequence[Finding]) -> dict[str, object]:
    kept = {name: value for name, value in fields.items() if name != OPEN_POINTS}
    return {**kept, OPEN_POINTS: [asdict(point) for point in points]} if points else kept


def _sections(ports: ResearchPorts, company: str) -> dict[str, Section]:
    return {section.key: section for section in ports.research.sections(company)}


def _named(keys: Sequence[str], findings: Sequence[str]) -> dict[str, list[Finding]]:
    named: dict[str, list[Finding]] = {key: [] for key in keys}
    for written in findings:
        for key, finding in _read(written, keys):
            named[key].append(finding)
    return named


def _read(written: str, keys: Sequence[str]) -> list[tuple[str, Finding]]:
    head, separator, rest = written.partition(": ")
    text = rest if separator and head not in keys else written
    key, _, about = text.partition(": ")
    if key not in keys:
        return [(each, Finding(NO_KEY_RULE, 0, text)) for each in keys]
    parts = about.split(": ", 2)
    if len(parts) == 3 and parts[0].isdecimal():
        line, rule, said = parts
        return [(key, Finding(rule, int(line), said))]
    return [(key, Finding(NO_KEY_RULE, 0, about))]
