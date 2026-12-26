from collections.abc import Mapping, Sequence
from dataclasses import asdict, replace

from solidus.research_items.ports.facade import Finding, Section
from solidus.research_items.usecases.catalogue import section_entry
from solidus.research_items.usecases.cited_figures import written_figures
from solidus.research_items.usecases.research_ports import ResearchPorts
from solidus.research_items.usecases.saving import checked, HELD, UNREAD

NO_KEY_RULE = "review"
OPEN_POINTS = "open_points"


def withhold_sections(ports: ResearchPorts, company: str, keys: Sequence[str], findings: Sequence[str],
                      already_cut: bool = False) -> tuple[str, ...]:
    """Each finding reads `<key>: <line>: <rule>: <text>`, after the reviewer's name when the engine put one.
    `already_cut` says that the findings are of reading for sense what was cut: every key has then been read."""
    named = _named(keys, findings)
    sections = _sections(ports, company)
    withheld = tuple(key for key in keys if named[key] and key in sections)
    for key in withheld:
        section = sections[key]
        added = tuple(dict.fromkeys([*(each for each in section.findings if each != UNREAD), *named[key]]))
        fields = section.fields
        if section.run_id is not None:
            fields = {**fields, HELD: fields.get(HELD) or {"run": section.run_id, "saved": already_cut and section.status == "passed"}}
        ports.research.save_section(replace(section, status="has_findings", findings=added, fields=fields))
    if already_cut:
        _mark_read(ports, company, keys)
    return withheld


def _mark_read(ports: ResearchPorts, company: str, keys: Sequence[str]) -> None:
    sections = _sections(ports, company)
    for key in keys:
        section = sections.get(key)
        if section is None or section.run_id is None or "figures" in section.fields.get(HELD, {}):
            continue
        marker = section.fields.get(HELD) or {"run": section.run_id, "saved": section.status == "passed"}
        held = {**marker, "figures": list(written_figures(section.body))}
        ports.research.save_section(replace(section, fields={**section.fields, HELD: held}))


def close_sections(ports: ResearchPorts, company: str, keys: Sequence[str], findings: Sequence[str],
                   points: Sequence[str], broken: Sequence[str] = ()) -> tuple[str, ...]:
    """Gives the state of the service's own check to each section that no open finding names, or that was saved
    again since it was withheld, unless it is still broken; then keeps the open points. Returns the keys still
    withheld."""
    named, unsound = _named(keys, findings), _named(keys, broken)
    sections = _sections(ports, company)
    for key in keys:
        section = sections.get(key)
        if section is None or unsound[key] or (named[key] and not section.fields.get(HELD, {}).get("saved")):
            continue
        status, found = checked(ports, company, section.body, section_entry(key).word_limit)
        fields = {name: value for name, value in section.fields.items() if name != HELD}
        ports.research.save_section(replace(section, status=status, findings=found, fields=fields))
    if broken:
        withhold_sections(ports, company, keys, broken)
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
