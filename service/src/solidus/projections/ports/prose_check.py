from collections.abc import Sequence
from typing import Protocol


class ProseCheck(Protocol):
    def findings(self, company: str, texts: Sequence[str]) -> list[list[str]]:
        """One list of sentences for each text, in order: its prose findings and figures that are not stored."""
        ...
