from collections.abc import Mapping, Sequence
from dataclasses import replace

from solidus.kernel.facade import ticker_symbol
from solidus.research_items.ports.facade import ItemRefused, Section
from solidus.research_items.usecases.catalogue import CALL_KEY, section_entry, SECTIONS
from solidus.research_items.usecases.cited_figures import reported_quarters
from solidus.research_items.usecases.panel_references import misplaced_references, unknown_references
from solidus.research_items.usecases.research_ports import ResearchPorts
from solidus.research_items.usecases.saving import (
    calling_run_id,
    checked,
    HELD,
    latest_stamp_of,
    no_period,
    UNREAD,
)

VERDICT_KEY = "verdict"


def save_section(ports: ResearchPorts, company: str, key: str, body: str) -> Section:
    reserved = ("verdict is written only by save_verdict",) if key == VERDICT_KEY else ()
    return _check_and_save(ports, company, key, body, {}, reserved)


def store_section(ports: ResearchPorts, company: str, key: str, body: str,
                  fields: Mapping[str, object], refusals: Sequence[str] = ()) -> Section:
    return _check_and_save(ports, company, key, body, fields, refusals)


def _check_and_save(ports: ResearchPorts, company: str, key: str, body: str, fields: Mapping[str, object],
                    known_refusals: Sequence[str]) -> Section:
    company = ticker_symbol(company)
    entry = section_entry(key)
    refusals = list(known_refusals)
    if entry is None:
        refusals.append(_unknown_key(key))
    if not body.strip():
        refusals.append("body is empty; write the section's prose")
    refusals.extend(misplaced_references(body))
    stamp = latest_stamp_of(ports, company)
    if stamp is None:
        refusals.append(no_period(company))
    else:
        refusals.extend(unreported_quarter(ports, company, key))
        refusals.extend(unknown_references(ports, company, body))
    if refusals:
        raise ItemRefused(refusals)
    status, findings = checked(ports, company, body, entry.word_limit)
    section = Section(company, key, entry.title, body, fields, status, findings, stamp, calling_run_id(), ports.now())
    ports.research.save_section(_held(ports, section))
    return section


def _held(ports: ResearchPorts, section: Section) -> Section:
    """What is stored: the run that had a section withheld sees its check, but the section stays withheld until
    that run closes it. Any other writer's text stands on its own."""
    kept = next((each.fields.get(HELD) for each in ports.research.sections(section.company)
                 if each.key == section.key), None)
    if kept is None or kept["run"] != section.run_id:
        return section
    return replace(section, status="has_findings", findings=(*section.findings, UNREAD),
                   fields={**section.fields, HELD: {**kept, "saved": True}})


def _unknown_key(key: str) -> str:
    keys = ", ".join(entry.key for entry in SECTIONS if entry.key != VERDICT_KEY)
    return f"key {key} is not a section key; use one of {keys}, or calls/<quarter> such as calls/FY2026Q1"


def unreported_quarter(ports: ResearchPorts, company: str, key: str) -> list[str]:
    call = CALL_KEY.fullmatch(key)
    if call is None:
        return []
    quarters = reported_quarters(ports, company)
    if call[1] in quarters:
        return []
    latest = quarters[0] if quarters else "none"
    return [f"{company} has reported no quarter {call[1]}; its latest is {latest}"]
