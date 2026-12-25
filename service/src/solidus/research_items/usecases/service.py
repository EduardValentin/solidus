from dataclasses import asdict

from solidus.research_items.ports.facade import Section
from solidus.research_items.usecases.catalogue import section_entry
from solidus.research_items.usecases.research_ports import ResearchPorts
from solidus.research_items.usecases.sections import save_section


class ResearchService:
    def __init__(self, ports: ResearchPorts) -> None:
        self._ports = ports

    def save_section(self, *, company: str, key: str, body: str) -> dict:
        return _section_answer(save_section(self._ports, company, key, body))


def _section_answer(section: Section) -> dict:
    return _saved_answer(f"section:{section.key}", section.title, section, section.body,
                         section_entry(section.key).word_limit)


def _saved_answer(item: str, title: str, saved: Section, text: str, word_limit: int) -> dict:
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
