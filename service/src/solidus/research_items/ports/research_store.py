from datetime import datetime
from typing import Protocol

from solidus.research_items.ports.items import Judgment, JudgmentTarget, Section, Stamp


class ResearchStore(Protocol):
    def save_section(self, section: Section) -> None: ...

    def save_judgment(self, judgment: Judgment) -> None: ...

    def confirm_judgment(self, company: str, target: JudgmentTarget, stamp: Stamp,
                         confirmed_at: datetime) -> Judgment | None: ...

    def sections(self, company: str) -> list[Section]: ...

    def judgments(self, company: str) -> list[Judgment]: ...
