from collections.abc import Callable, Sequence
from dataclasses import dataclass


@dataclass(frozen=True)
class QuarterPorts:
    research: Callable[[str], dict | None]
    """Every item `read_research` lists, with `company` and `latest`; None when the company is not loaded."""
    depth: Callable[[str], str | None]
    latest_quarter: Callable[[str], str | None]
    """Written FY2026Q1."""
    kpis_waiting: Callable[[str], Sequence[tuple[str, str]]]
    """The name and the label of each."""
    budget_usd: float
