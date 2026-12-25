from collections.abc import Callable

from solidus.explanations.ports.facade import Entry
from solidus.kernel.facade import KpiDefinition


class KpiMeanings:
    source = "kpi"

    def __init__(self, definition: Callable[[str, str], KpiDefinition | None]) -> None:
        self._definition = definition

    def meaning(self, company: str, name: str) -> Entry | None:
        found = self._definition(company, name)
        return None if found is None else Entry(what=found.meaning, why_it_matters=None, label=found.label)
