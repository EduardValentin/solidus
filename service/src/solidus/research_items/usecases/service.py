from dataclasses import asdict

from solidus.research_items.ports.facade import Judgment, JudgmentTarget, Section
from solidus.research_items.usecases.catalogue import JUDGMENT_WORD_LIMIT, section_entry, STANDARD_JUDGMENTS
from solidus.research_items.usecases.judgments import confirm_judgment, save_judgment
from solidus.research_items.usecases.research_ports import ResearchPorts
from solidus.research_items.usecases.sections import save_section


class ResearchService:
    def __init__(self, ports: ResearchPorts) -> None:
        self._ports = ports

    def save_section(self, *, company: str, key: str, body: str) -> dict:
        return _section_answer(save_section(self._ports, company, key, body))

    def save_judgment(self, *, company: str, target: str, level: str, text: str, sources: list[dict]) -> dict:
        return _judgment_answer(save_judgment(self._ports, company, target, level, text, sources))

    def confirm_judgment(self, *, company: str, target: str) -> dict:
        judgment = confirm_judgment(self._ports, company, target)
        return {**_judgment_answer(judgment), "confirmed_at": judgment.confirmed_at.isoformat()}


def _section_answer(section: Section) -> dict:
    return _saved_answer(f"section:{section.key}", section.title, section, section.body,
                         section_entry(section.key).word_limit)


def _judgment_answer(judgment: Judgment) -> dict:
    target = judgment.target
    answer = _saved_answer(f"judgment:{target.kind}:{target.name}", _title(target), judgment, judgment.text,
                           JUDGMENT_WORD_LIMIT)
    return {**answer, "level": judgment.level}


def _title(target: JudgmentTarget) -> str:
    if target.kind != "statement":
        return target.name
    return next(entry.title for entry in STANDARD_JUDGMENTS if entry.key == target.name)


def _saved_answer(item: str, title: str, saved: Section | Judgment, text: str, word_limit: int) -> dict:
    return {
        "item": item,
        "title": title,
        "status": saved.status,
        "findings": [asdict(finding) for finding in saved.findings],
        "words": len(text.split()),
        "word_limit": word_limit,
        "period_end": saved.stamp.period_end.isoformat(),
        "annual_fiscal_year": saved.stamp.annual_fiscal_year,
    }
