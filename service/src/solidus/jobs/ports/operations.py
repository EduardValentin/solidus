from typing import Protocol


class JobOperations(Protocol):
    def recover_interrupted(self) -> int: ...

    def work_next(self) -> bool: ...
