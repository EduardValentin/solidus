from collections.abc import Sequence


class Refused(Exception):
    def __init__(self, reasons: Sequence[str]) -> None:
        super().__init__("; ".join(reasons))
        self.reasons = tuple(reasons)


class RunRefused(Refused):
    pass


class BadAgentDefinition(Refused):
    pass


class UnknownAgent(Exception):
    def __init__(self, name: str, names: Sequence[str]) -> None:
        super().__init__(f"{name} is not an agent; use one of {', '.join(names)}")


class UnknownRun(Exception):
    def __init__(self, run_id: int) -> None:
        super().__init__(f"no run {run_id}")


class OutsideRunScope(Exception):
    pass
