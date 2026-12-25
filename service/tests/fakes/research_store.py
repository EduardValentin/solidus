import copy
from dataclasses import replace
from datetime import datetime

from solidus.research_items.ports.facade import Judgment, JudgmentTarget, Section, Stamp


class InMemoryResearchStore:
    def __init__(self) -> None:
        self._sections: dict[tuple[str, str], Section] = {}
        self._judgments: dict[tuple[str, str, str], Judgment] = {}

    def save_section(self, section: Section) -> None:
        self._sections[section.company, section.key] = copy.deepcopy(section)

    def save_judgment(self, judgment: Judgment) -> None:
        self._judgments[judgment.company, judgment.target.kind, judgment.target.name] = copy.deepcopy(judgment)

    def confirm_judgment(self, company: str, target: JudgmentTarget, stamp: Stamp,
                         confirmed_at: datetime) -> Judgment | None:
        key = company, target.kind, target.name
        if key not in self._judgments:
            return None
        self._judgments[key] = replace(self._judgments[key], stamp=stamp, confirmed_at=confirmed_at)
        return copy.deepcopy(self._judgments[key])

    def sections(self, company: str) -> list[Section]:
        return [copy.deepcopy(item) for key, item in sorted(self._sections.items()) if key[0] == company]

    def judgments(self, company: str) -> list[Judgment]:
        return [copy.deepcopy(item) for key, item in sorted(self._judgments.items()) if key[0] == company]
