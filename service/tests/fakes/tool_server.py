from collections.abc import Callable

from mcp.server import MCPServer

from solidus.interfaces.mcp.facade import build_server, build_tool_endpoint, ToolEndpoint
from solidus.interfaces.wire.facade import Operations

RUN_HEADER = "X-Research-Run"


class RecordingRunScope:
    """Allows every write, or raises `refusal`."""

    def __init__(self, refusal: Exception | None = None) -> None:
        self.refusal = refusal
        self.asked: list[dict] = []
        self.reported: list[dict] = []
        self.while_asked: Callable[[], None] = lambda: None

    def allow_write(self, *, run_id: int, step: str, company: str) -> None:
        self.asked.append({"run_id": run_id, "step": step, "company": company})
        self.while_asked()
        if self.refusal is not None:
            raise self.refusal

    def report_findings(self, *, run_id: int, step: str, findings: list[str]) -> dict:
        self.reported.append({"run_id": run_id, "step": step, "findings": findings})
        return {"recorded": len(findings)}


def tool_server(operations: Operations) -> MCPServer:
    return build_server(operations, RecordingRunScope(), RUN_HEADER)


def tool_endpoint(operations: Operations, run_scope: RecordingRunScope | None = None,
                  run_header: str = RUN_HEADER) -> ToolEndpoint:
    return build_tool_endpoint(operations, run_scope or RecordingRunScope(), run_header)
