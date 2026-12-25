from typing import Annotated, Any

from mcp.server import MCPServer
from pydantic import Field, WithJsonSchema

from solidus.interfaces.mcp.answers import answer, Result
from solidus.interfaces.mcp.registration import tool_registration
from solidus.interfaces.wire.facade import descriptions
from solidus.projections.ports.facade import ProjectionOperations

Company = Annotated[str, Field(description=descriptions.COMPANY)]
Entries = Annotated[Any, WithJsonSchema(descriptions.PROJECTION_ENTRIES_SCHEMA),
                    Field(description=descriptions.PROJECTION_ENTRIES)]


def register(server: MCPServer, operations: ProjectionOperations) -> None:
    described = tool_registration(server)

    @described(descriptions.SAVE_PROJECTION_TREE)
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

    @described(descriptions.SET_PROJECTION_VALUES)
    def set_projection_values(
        company: Company,
        case: Annotated[str, Field(description=descriptions.CHANGED_CASE)],
        values: Entries,
    ) -> Result:
        return answer("set_projection_values", lambda: operations.set_projection_values(
            company=company, case=case, values=values))

    @described(descriptions.SETTLE_PROJECTION)
    def settle_projection(company: Company) -> Result:
        return answer("settle_projection", lambda: operations.settle_projection(company=company))

    @described(descriptions.READ_PROJECTION)
    def read_projection(company: Company) -> Result:
        return answer("read_projection", lambda: operations.read_projection(company=company))
