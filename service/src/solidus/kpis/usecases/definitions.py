import re
from dataclasses import asdict

from solidus.collection.ports.facade import UNITS
from solidus.kernel.facade import KPI_DOCUMENT_KINDS, KPI_PERIOD_TYPES, KpiDefinition
from solidus.kpis.ports.facade import KpiRefused
from solidus.kpis.usecases.kpi_ports import KpiPorts, loaded_company

MAXIMUM_MEANING_WORDS = 40
_NAME = re.compile(r"[a-z][a-z0-9_]{0,59}")


def define_kpi(ports: KpiPorts, definition: KpiDefinition) -> dict:
    loaded_company(ports.storage, definition.company)
    reasons = _field_reasons(definition) + _change_reasons(ports, definition)
    if reasons:
        raise KpiRefused(reasons)
    ports.store.save_definition(definition)
    return asdict(definition)


def _field_reasons(definition: KpiDefinition) -> list[str]:
    reasons = []
    if not _NAME.fullmatch(definition.name):
        reasons.append("name must be lower-case letters, digits and underscores, starting with a letter, "
                       "at most 60 characters, such as stores_opened")
    if not definition.label.strip():
        reasons.append("label is required: give the name a reader sees, such as Stores opened")
    if not 0 < len(definition.meaning.split()) <= MAXIMUM_MEANING_WORDS:
        reasons.append("meaning is required: give one sentence of at most 40 words that says what the KPI counts")
    if definition.unit not in UNITS:
        reasons.append(f"unit must be one of {', '.join(UNITS)}")
    if definition.period_type not in KPI_PERIOD_TYPES:
        reasons.append(f"period_type must be one of {', '.join(KPI_PERIOD_TYPES)}")
    if definition.where_reported not in KPI_DOCUMENT_KINDS:
        reasons.append(f"where_reported must be one of {', '.join(KPI_DOCUMENT_KINDS)}")
    return reasons


def _change_reasons(ports: KpiPorts, definition: KpiDefinition) -> list[str]:
    saved = ports.store.definition(definition.company, definition.name)
    if saved is None or (saved.unit, saved.period_type) == (definition.unit, definition.period_type):
        return []
    if not ports.store.values(definition.company, definition.name):
        return []
    return [f"{saved.name} has values recorded in {saved.unit} per {saved.period_type}; "
            "define a KPI with another name to change its unit or period type"]
