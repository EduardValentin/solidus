from dataclasses import asdict

from solidus.research_items.ports.facade import Judgment, Section
from solidus.research_items.usecases.catalogue import JUDGMENT_WORD_LIMIT, section_entry
from solidus.research_items.usecases.items import judgment_item, section_item, title_of
from solidus.research_items.usecases.judgments import confirm_judgment, save_judgment
from solidus.research_items.usecases.panel_references import word_count
from solidus.research_items.usecases.reading import read_research, read_research_item
from solidus.research_items.usecases.research_ports import ResearchPorts
from solidus.research_items.usecases.sections import save_section
from solidus.research_items.usecases.verdicts import read_verdict, save_verdict


class ResearchService:
    def __init__(self, ports: ResearchPorts) -> None:
        self._ports = ports

    def save_section(self, *, company: str, key: str, body: str) -> dict:
        return _section_answer(save_section(self._ports, company, key, body))

    def save_verdict(self, *, company: str, business_fundamentals: str, management: str, body: str) -> dict:
        section = save_verdict(self._ports, company, business_fundamentals, management, body)
        judged = {name: section.fields[name] for name in ("business_fundamentals", "management", "conclusion")}
        return {**_section_answer(section), **judged}

    def read_verdict(self, *, company: str) -> dict:
        return read_verdict(self._ports, company)

    def save_judgment(self, *, company: str, target: str, level: str, text: str, sources: list[dict]) -> dict:
        return _judgment_answer(save_judgment(self._ports, company, target, level, text, sources))

    def confirm_judgment(self, *, company: str, target: str) -> dict:
        judgment = confirm_judgment(self._ports, company, target)
        return {**_judgment_answer(judgment), "confirmed_at": judgment.confirmed_at.isoformat()}

    def read_research(self, *, company: str, include_text: bool, limit: int, offset: int) -> dict:
        return read_research(self._ports, company, include_text, limit, offset)

    def read_research_item(self, *, company: str, item: str) -> dict:
        return read_research_item(self._ports, company, item)


def _section_answer(section: Section) -> dict:
    return _saved_answer(section_item(section.key), section.title, section, section.body,
                         section_entry(section.key).word_limit)


def _judgment_answer(judgment: Judgment) -> dict:
    target = judgment.target
    answer = _saved_answer(judgment_item(target), title_of(target), judgment, judgment.text,
                           JUDGMENT_WORD_LIMIT)
    return {**answer, "level": judgment.level}


def _saved_answer(item: str, title: str, saved: Section | Judgment, text: str, word_limit: int) -> dict:
    return {
        "item": item,
        "title": title,
        "status": saved.status,
        "findings": [asdict(finding) for finding in saved.findings],
        "words": word_count(text),
        "word_limit": word_limit,
        "period_end": saved.stamp.period_end.isoformat(),
        "annual_fiscal_year": saved.stamp.annual_fiscal_year,
    }
