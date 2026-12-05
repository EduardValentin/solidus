from typing import Protocol


class Diagnostics(Protocol):
    def exception(self, message: str, *arguments: object) -> None: ...

    def warning(self, message: str, *arguments: object) -> None: ...
