from typing import Annotated

from mcp.server import MCPServer
from pydantic import Field

from solidus.interfaces.mcp.answers import answer, Result
from solidus.interfaces.mcp.registration import tool_registration
from solidus.interfaces.mcp.run_scope import READS, RunGate, writes
from solidus.interfaces.wire.facade import descriptions
from solidus.kpis.ports.facade import KpiOperations

Company = Annotated[str, Field(description=descriptions.COMPANY)]
Name = Annotated[str, Field(description=descriptions.KPI_NAME)]


def register(server: MCPServer, operations: KpiOperations, gate: RunGate) -> None:
    described = tool_registration(server, gate)

    @described(descriptions.DEFINE_KPI, scope=writes("company"))
    def define_kpi(
        company: Company,
        name: Name,
        label: Annotated[str, Field(description=descriptions.KPI_LABEL)],
        meaning: Annotated[str, Field(description=descriptions.KPI_MEANING)],
        unit: Annotated[str, Field(description=descriptions.KPI_UNIT)],
        period_type: Annotated[str, Field(description=descriptions.KPI_PERIOD_TYPE)],
        where_reported: Annotated[str, Field(description=descriptions.KPI_WHERE_REPORTED)],
    ) -> Result:
        return answer("define_kpi", lambda: operations.define_kpi(
            company=company, name=name, label=label, meaning=meaning, unit=unit, period_type=period_type,
            where_reported=where_reported))

    @described(descriptions.RECORD_KPI_VALUE, scope=writes("company"))
    def record_kpi_value(
        company: Company,
        name: Name,
        period: Annotated[str, Field(description=descriptions.KPI_PERIOD)],
        number_as_written: Annotated[str, Field(description=descriptions.KPI_NUMBER)],
        scale: Annotated[str, Field(description=descriptions.KPI_SCALE)],
        document: Annotated[str, Field(description=descriptions.KPI_DOCUMENT)],
        passage: Annotated[str, Field(description=descriptions.KPI_PASSAGE)],
        scale_passage: Annotated[str | None, Field(description=descriptions.KPI_SCALE_PASSAGE)] = None,
    ) -> Result:
        return answer("record_kpi_value", lambda: operations.record_kpi_value(
            company=company, name=name, period=period, number_as_written=number_as_written, scale=scale,
            document=document, passage=passage, scale_passage=scale_passage))

    @described(descriptions.READ_KPIS_BY_RULE, scope=writes("company"))
    def read_kpis_by_rule(company: Company) -> Result:
        return answer("read_kpis_by_rule", lambda: operations.read_kpis_by_rule(company=company))

    @described(descriptions.LIST_KPIS, scope=READS)
    def list_kpis(
        company: Company,
        limit: Annotated[int, Field(description=descriptions.KPI_LIMIT)] = 50,
        offset: Annotated[int, Field(description=descriptions.KPI_OFFSET)] = 0,
    ) -> Result:
        return answer("list_kpis", lambda: operations.list_kpis(company=company, limit=limit, offset=offset))
