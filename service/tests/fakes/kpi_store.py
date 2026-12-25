from solidus.kernel.facade import KpiDefinition, KpiValue


class InMemoryKpiStore:
    def __init__(self) -> None:
        self._definitions: dict[tuple[str, str], KpiDefinition] = {}
        self._values: dict[tuple[str, str, int, int | None], KpiValue] = {}

    def definitions(self, company: str) -> list[KpiDefinition]:
        return [each for key, each in sorted(self._definitions.items()) if key[0] == company]

    def definition(self, company: str, name: str) -> KpiDefinition | None:
        return self._definitions.get((company, name))

    def save_definition(self, definition: KpiDefinition) -> None:
        self._definitions[definition.company, definition.name] = definition

    def values(self, company: str, name: str | None = None) -> list[KpiValue]:
        found = [each for each in self._values.values() if each.company == company and name in (None, each.name)]
        return sorted(found, key=lambda each: (each.name, each.fiscal_year, each.fiscal_quarter or 0))

    def save_value(self, value: KpiValue) -> None:
        if (value.company, value.name) not in self._definitions:
            raise ValueError(f"{value.company} has no KPI named {value.name}")
        self._values[value.company, value.name, value.fiscal_year, value.fiscal_quarter] = value
