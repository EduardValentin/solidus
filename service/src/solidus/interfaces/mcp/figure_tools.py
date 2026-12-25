from typing import Annotated

from mcp.server import MCPServer
from pydantic import Field

from solidus.figure_addresses.ports.facade import FigureOperations
from solidus.interfaces.mcp.answers import answer, Result
from solidus.interfaces.mcp.registration import tool_registration
from solidus.interfaces.mcp.run_scope import READS, RunGate
from solidus.interfaces.wire.facade import descriptions


def register(server: MCPServer, operations: FigureOperations, gate: RunGate) -> None:
    described = tool_registration(server, gate)

    @described(descriptions.LIST_FIGURES, scope=READS)
    def list_figures(ticker: Annotated[str, Field(description=descriptions.COMPANY)]) -> Result:
        return answer("list_figures", lambda: {"figures": operations.list_figures(ticker=ticker)})

    @described(descriptions.RESOLVE_FIGURE, scope=READS)
    def resolve_figure(
        company: Annotated[str, Field(description=descriptions.COMPANY)],
        source: Annotated[str, Field(description=descriptions.FIGURE_SOURCE)],
        name: Annotated[str, Field(description=descriptions.FIGURE_NAME)],
        period_type: Annotated[str, Field(description=descriptions.FIGURE_PERIOD_TYPE)],
    ) -> Result:
        return answer("resolve_figure", lambda: operations.resolve_figure(
            company=company, source=source, name=name, period_type=period_type))
