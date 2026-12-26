from typing import Annotated

from mcp.server import MCPServer
from pydantic import Field

from solidus.interfaces.mcp.answers import answer, Result
from solidus.interfaces.mcp.registration import tool_registration
from solidus.interfaces.mcp.run_scope import READS, RunGate
from solidus.interfaces.wire.facade import descriptions
from solidus.quarter_updates.ports.facade import QuarterUpdateOperations


def register(server: MCPServer, operations: QuarterUpdateOperations, gate: RunGate) -> None:
    described = tool_registration(server, gate)

    @described(descriptions.PREVIEW_QUARTER_UPDATE, scope=READS)
    def preview_quarter_update(ticker: Annotated[str, Field(description=descriptions.COMPANY)]) -> Result:
        return answer("preview_quarter_update", lambda: operations.preview_quarter_update(ticker=ticker))
