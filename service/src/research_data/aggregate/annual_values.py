from collections.abc import Mapping
from types import MappingProxyType

from research_data.aggregate.annual import AnnualFacts
from research_data.aggregate.filed_statements import FiledStatements, latest_filed_value


class AnnualValues:
    def __init__(self, annual: AnnualFacts, filed: Mapping[int, FiledStatements]):
        self.annual = annual
        self.filed = filed
        self._values: dict[str, Mapping[int, float]] = {}

    def from_filed_statement(self, concept: str) -> bool:
        return not self.annual.carries(concept)

    def values(self, concept: str) -> Mapping[int, float]:
        if concept not in self._values:
            found = self._filed_values(concept) if self.from_filed_statement(concept) else self.annual.values(concept)
            self._values[concept] = MappingProxyType(found)
        return self._values[concept]

    def _filed_values(self, concept: str) -> dict[int, float]:
        statement = self._statement_showing(concept)
        if statement is None:
            return {}
        shown = {
            year: latest_filed_value(self.filed, statement, concept, year, self.annual.period_end(year))
            for year in self.annual.fiscal_years
        }
        return {year: value for year, value in shown.items() if value is not None}

    def _statement_showing(self, concept: str) -> str | None:
        for report_year in sorted(self.filed, reverse=True):
            statements = self.filed[report_year]
            for statement in statements.rows:
                if concept in statements.concepts(statement):
                    return statement
        return None
