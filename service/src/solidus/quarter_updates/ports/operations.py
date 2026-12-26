from typing import Protocol


class QuarterUpdateOperations(Protocol):
    def preview_quarter_update(self, *, ticker: str) -> dict: ...
