import copy

from solidus.research_items.ports.facade import Judgment, Section


class InMemoryResearchStore:
    def __init__(self) -> None:
        self._sections: dict[tuple[str, str], Section] = {}
        self._judgments: dict[tuple[str, str, str], Judgment] = {}

    def save_section(self, section: Section) -> None:
        self._sections[section.company, section.key] = copy.deepcopy(section)

    def save_judgment(self, judgment: Judgment) -> None:
        self._judgments[judgment.company, judgment.target.kind, judgment.target.name] = copy.deepcopy(judgment)

    def sections(self, company: str) -> list[Section]:
        return [copy.deepcopy(item) for key, item in sorted(self._sections.items()) if key[0] == company]

    def judgments(self, company: str) -> list[Judgment]:
        return [copy.deepcopy(item) for key, item in sorted(self._judgments.items()) if key[0] == company]
