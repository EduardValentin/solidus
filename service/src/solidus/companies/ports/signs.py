from dataclasses import dataclass
from typing import Literal, Protocol

Depth = Literal["loaded", "researched", "projected"]


@dataclass(frozen=True)
class CompanySigns:
    depth: Depth | None
    waiting: tuple[str, ...]


class CompanySignSource(Protocol):
    def signs(self, company: str) -> CompanySigns: ...
