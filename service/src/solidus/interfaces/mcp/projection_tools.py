from typing import Annotated, Any

from mcp.server import MCPServer
from pydantic import Field, WithJsonSchema

from solidus.interfaces.mcp.answers import answer, Result
from solidus.interfaces.mcp.registration import tool_registration
from solidus.interfaces.mcp.run_scope import READS, RunGate, writes
from solidus.interfaces.wire.facade import descriptions
from solidus.projections.ports.facade import DEFAULT_PROJECTIONS, ProjectionOperations

Company = Annotated[str, Field(description=descriptions.COMPANY)]
Entries = Annotated[Any, WithJsonSchema(descriptions.PROJECTION_ENTRIES_SCHEMA),
                    Field(description=descriptions.PROJECTION_ENTRIES)]


def register(server: MCPServer, operations: ProjectionOperations, gate: RunGate) -> None:
    described = tool_registration(server, gate)

    @described(descriptions.SAVE_PROJECTION_TREE, scope=writes("company"))
    def save_projection_tree(
        company: Company,
        nodes: Annotated[Any, WithJsonSchema(descriptions.PROJECTION_NODES_SCHEMA),
                         Field(description=descriptions.PROJECTION_NODES)],
        base_fiscal_year: Annotated[Any, WithJsonSchema({"anyOf": [{"type": "integer"}, {"type": "null"}]}),
                                    Field(description=descriptions.BASE_FISCAL_YEAR)] = None,
        values: Annotated[Any, WithJsonSchema(descriptions.PROJECTION_CASE_VALUES_SCHEMA),
                          Field(description=descriptions.PROJECTION_CASE_VALUES)] = None,
    ) -> Result:
        return answer("save_projection_tree", lambda: operations.save_projection_tree(
            company=company, nodes=nodes, base_fiscal_year=base_fiscal_year, values=values))

    @described(descriptions.SET_PROJECTION_VALUES, scope=writes("company"))
    def set_projection_values(
        company: Company,
        case: Annotated[str, Field(description=descriptions.CHANGED_CASE)],
        values: Entries,
    ) -> Result:
        return answer("set_projection_values", lambda: operations.set_projection_values(
            company=company, case=case, values=values))

    @described(descriptions.SET_PROJECTION_REASONING, scope=writes("company"))
    def set_projection_reasoning(
        company: Company,
        lens: Annotated[Any, WithJsonSchema({"anyOf": [{"type": "string"}, {"type": "null"}]}),
                        Field(description=descriptions.LENS)] = None,
        rationale: Annotated[Any, WithJsonSchema({"anyOf": [{"type": "string"}, {"type": "null"}]}),
                             Field(description=descriptions.RATIONALE)] = None,
        basis: Annotated[Any, WithJsonSchema(descriptions.BASIS_SCHEMA), Field(description=descriptions.BASIS)] = None,
    ) -> Result:
        return answer("set_projection_reasoning", lambda: operations.set_projection_reasoning(
            company=company, lens=lens, rationale=rationale, basis=basis))

    @described(descriptions.SETTLE_PROJECTION, scope=writes("company"))
    def settle_projection(company: Company) -> Result:
        return answer("settle_projection", lambda: operations.settle_projection(company=company))

    @described(descriptions.READ_PROJECTION, scope=READS)
    def read_projection(company: Company) -> Result:
        return answer("read_projection", lambda: operations.read_projection(company=company))

    @described(descriptions.READ_PROJECTION_TRACKING, scope=READS)
    def read_projection_tracking(company: Company) -> Result:
        return answer("read_projection_tracking", lambda: operations.read_projection_tracking(company=company))

    @described(descriptions.LIST_PROJECTIONS, scope=READS)
    def list_projections(
        query: Annotated[str | None, Field(description=descriptions.PROJECTION_QUERY)] = None,
        case: Annotated[str | None, Field(description=descriptions.FILTER_CASE)] = None,
        status: Annotated[str | None, Field(description=descriptions.FILTER_STATUS)] = None,
        min_return_pct: Annotated[float | None, Field(description=descriptions.MINIMUM_RETURN)] = None,
        limit: Annotated[int, Field(description=descriptions.PROJECTION_LIMIT)] = DEFAULT_PROJECTIONS,
        offset: Annotated[int, Field(description=descriptions.PROJECTION_OFFSET)] = 0,
    ) -> Result:
        return answer("list_projections", lambda: operations.list_projections(
            query=query, case=case, status=status, min_return_pct=min_return_pct, limit=limit, offset=offset))
