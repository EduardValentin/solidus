from collections.abc import Iterable
from dataclasses import asdict, dataclass

from solidus.companies.ports.facade import NotFound
from solidus.kernel.facade import ticker_symbol
from solidus.research_items.ports.facade import (
    ItemRefused,
    Judgment,
    JudgmentTarget,
    RenewedBy,
    Section,
    Stamp,
)
from solidus.research_items.usecases.catalogue import (
    CALL_KEY,
    section_entry,
    SECTIONS,
    STANDARD_JUDGMENTS,
)
from solidus.research_items.usecases.cited_figures import quarters_of
from solidus.research_items.usecases.items import (
    judgment_item,
    judgment_renewed_by,
    section_item,
    standard_entry,
    title_of,
)
from solidus.research_items.usecases.panel_references import word_count
from solidus.research_items.usecases.renewal import latest_stamp, needs_renewal
from solidus.research_items.usecases.research_ports import reading, ResearchPorts
from solidus.research_items.usecases.sections import unreported_quarter
from solidus.research_items.usecases.targets import malformed_target, parsed_target

LIMIT_RANGE = range(1, 101)
DETAIL = ("text", "sources", "findings", "fields")


@dataclass(frozen=True)
class CompanyPeriods:
    latest: Stamp | None
    quarters: tuple[str, ...]


def read_research(ports: ResearchPorts, company: str, include_text: bool, limit: int, offset: int) -> dict:
    company = ticker_symbol(company)
    periods = _periods(ports, company)
    items = _all_items(ports, company, periods)
    start = max(offset, 0)
    end = start + min(max(limit, LIMIT_RANGE.start), LIMIT_RANGE[-1])
    shown = items[start:end]
    if not include_text:
        shown = [{key: value for key, value in item.items() if key not in DETAIL} for item in shown]
    latest = periods.latest
    return {
        "latest": None if latest is None else {"period_end": latest.period_end.isoformat(),
                                               "annual_fiscal_year": latest.annual_fiscal_year},
        "items": shown,
        "more": max(len(items) - end, 0),
    }


def read_research_item(ports: ResearchPorts, company: str, item: str) -> dict:
    company = ticker_symbol(company)
    periods = _periods(ports, company)
    kind, _, name = item.partition(":")
    if kind == "section" and section_entry(name) is not None:
        saved = next((section for section in ports.research.sections(company) if section.key == name), None)
        if saved is None:
            _refuse(unreported_quarter(ports, company, name))
        return _section(name, saved, periods.latest)
    if kind == "judgment":
        _refuse(malformed_target(name))
        target = parsed_target(name)
        saved = next((each for each in ports.research.judgments(company) if each.target == target), None)
        if saved is None and target.kind != "statement":
            raise ItemRefused([f"{company} has no judgment on {name}; save one with save_judgment"])
        return _judgment(target, saved, periods.latest)
    raise ItemRefused([f"item {item} is not an item; write section:<key> or judgment:<target>"])


def not_loaded(company: str) -> NotFound:
    return NotFound(f"{company} is not loaded; load it with request_load first")


def _refuse(reasons: list[str]) -> None:
    if reasons:
        raise ItemRefused(reasons)


def _periods(ports: ResearchPorts, company: str) -> CompanyPeriods:
    with reading(ports) as reader:
        if reader.known_company(company) is None:
            raise not_loaded(company)
        values = reader.line_item_values(company)
    return CompanyPeriods(latest_stamp(values), quarters_of(values))


def _all_items(ports: ResearchPorts, company: str, periods: CompanyPeriods) -> list[dict]:
    sections = {section.key: section for section in ports.research.sections(company)}
    judgments = {judgment.target: judgment for judgment in ports.research.judgments(company)}
    standard = [JudgmentTarget("statement", entry.key) for entry in STANDARD_JUDGMENTS]
    others = sorted(judgments.keys() - set(standard), key=lambda target: (target.kind, target.name))
    return [
        *(_section(key, sections.get(key), periods.latest) for key in _section_keys(periods.quarters, sections)),
        *(_judgment(target, judgments.get(target), periods.latest) for target in (*standard, *others)),
    ]


def _section_keys(reported: Iterable[str], saved: Iterable[str]) -> list[str]:
    calls = {f"calls/{quarter}" for quarter in reported} | {key for key in saved if CALL_KEY.fullmatch(key)}
    return [*(entry.key for entry in SECTIONS), *sorted(calls, reverse=True)]


def _section(key: str, saved: Section | None, latest: Stamp | None) -> dict:
    entry = section_entry(key)
    return _item(section_item(key), "section", entry.title, entry.renewed_by, saved, latest,
                 text=None if saved is None else saved.body,
                 fields={} if saved is None else dict(saved.fields))


def _judgment(target: JudgmentTarget, saved: Judgment | None, latest: Stamp | None) -> dict:
    entry = standard_entry(target)
    item = _item(judgment_item(target), "judgment", title_of(target), judgment_renewed_by(target), saved, latest,
                 text=None if saved is None else saved.text,
                 sources=[] if saved is None else [asdict(source) for source in saved.sources])
    return {**item, "level": None if saved is None else saved.level,
            "shown_with": None if entry is None else entry.shown_with}


def _item(item: str, kind: str, title: str, renewed_by: RenewedBy, saved: Section | Judgment | None,
          latest: Stamp | None, *, text: str | None, sources: list[dict] | None = None,
          fields: dict | None = None) -> dict:
    return {
        "item": item,
        "kind": kind,
        "title": title,
        "state": "missing" if saved is None else saved.status,
        "level": None,
        "shown_with": None,
        "renewed_by": renewed_by,
        "needs_renewal": (saved is not None and latest is not None
                          and needs_renewal(renewed_by, saved.stamp, latest)),
        "rests_on": None if saved is None else _rests_on(renewed_by, saved.stamp),
        "findings_count": 0 if saved is None else len(saved.findings),
        "words": None if text is None else word_count(text),
        "saved_at": None if saved is None else saved.saved_at.isoformat(),
        "run_id": None if saved is None else saved.run_id,
        "text": text,
        "sources": sources or [],
        "findings": [] if saved is None else [asdict(finding) for finding in saved.findings],
        "fields": fields or {},
    }


def _rests_on(renewed_by: RenewedBy, stamp: Stamp) -> str:
    return f"FY{stamp.annual_fiscal_year}" if renewed_by == "annual_report" else stamp.period_end.isoformat()
