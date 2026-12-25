from typing import Annotated

from mcp.server import MCPServer
from pydantic import Field

from solidus.interfaces.mcp.answers import answer, Result
from solidus.interfaces.mcp.registration import tool_registration
from solidus.interfaces.mcp.run_scope import READS, RunGate
from solidus.interfaces.wire.facade import descriptions
from solidus.runs.ports.facade import RunOperations


def register(server: MCPServer, operations: RunOperations, gate: RunGate) -> None:
    described = tool_registration(server, gate)

    @described(descriptions.READ_USAGE, scope=READS)
    def read_usage(
        company: Annotated[str | None, Field(description=descriptions.USAGE_COMPANY_FILTER)] = None,
        limit: Annotated[int, Field(description=descriptions.USAGE_LIMIT)] = 50,
        offset: Annotated[int, Field(description=descriptions.OFFSET)] = 0,
    ) -> Result:
        return answer("read_usage", lambda: operations.read_usage(company=company, limit=limit, offset=offset))
