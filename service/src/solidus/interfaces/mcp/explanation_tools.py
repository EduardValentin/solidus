from typing import Annotated

from mcp.server import MCPServer
from pydantic import Field

from solidus.explanations.ports.facade import DEFAULT_ENTRIES, ExplanationOperations
from solidus.interfaces.mcp.answers import answer, Result
from solidus.interfaces.mcp.registration import tool_registration
from solidus.interfaces.mcp.run_scope import READS, RunGate
from solidus.interfaces.wire.facade import descriptions


def register(server: MCPServer, operations: ExplanationOperations, gate: RunGate) -> None:
    described = tool_registration(server, gate)

    @described(descriptions.EXPLAIN_FIGURE, scope=READS)
    def explain_figure(
        ticker: Annotated[str, Field(description=descriptions.COMPANY)],
        source: Annotated[str, Field(description=descriptions.FIGURE_SOURCE)],
        name: Annotated[str, Field(description=descriptions.FIGURE_NAME)],
        period_type: Annotated[str, Field(description=descriptions.FIGURE_PERIOD_TYPE)] = "FY",
    ) -> Result:
        return answer("explain_figure", lambda: operations.explain_figure(
            ticker=ticker, source=source, name=name, period_type=period_type))

    @described(descriptions.LIST_EXPLANATIONS, scope=READS)
    def list_explanations(
        kind: Annotated[str, Field(description=descriptions.EXPLANATION_KIND)],
        limit: Annotated[int, Field(description=descriptions.EXPLANATION_LIMIT)] = DEFAULT_ENTRIES,
        offset: Annotated[int, Field(description=descriptions.EXPLANATION_OFFSET)] = 0,
    ) -> Result:
        return answer("list_explanations", lambda: operations.list_explanations(
            kind=kind, limit=limit, offset=offset))
