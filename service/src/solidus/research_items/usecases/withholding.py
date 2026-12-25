from collections.abc import Sequence
from dataclasses import replace

from solidus.research_items.ports.facade import Finding
from solidus.research_items.usecases.research_ports import ResearchPorts

NO_KEY_RULE = "review"


def withhold_sections(ports: ResearchPorts, company: str, keys: Sequence[str],
                      findings: Sequence[str]) -> tuple[str, ...]:
    """Each finding reads `<key>: <line>: <rule>: <text>`, after the reviewer's name when the engine put one."""
    named: dict[str, list[Finding]] = {key: [] for key in keys}
    for written in findings:
        for key, finding in _read(written, keys):
            named[key].append(finding)
    sections = {section.key: section for section in ports.research.sections(company)}
    withheld = tuple(key for key in keys if named[key] and key in sections)
    for key in withheld:
        section = sections[key]
        added = tuple(dict.fromkeys([*section.findings, *named[key]]))
        ports.research.save_section(replace(section, status="has_findings", findings=added))
    return withheld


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
