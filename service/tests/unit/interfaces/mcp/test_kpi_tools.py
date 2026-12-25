import anyio
from mcp import Client

from fakes import RecordingOperations, RecordingRunScope, operations_with, tool_server
from fakes.tool_server import RUN_HEADER
from solidus.interfaces.mcp import kpi_tools
from solidus.interfaces.mcp.run_scope import run_gate
from solidus.kpis.ports.facade import KpiRefused

DEFINITION = {"company": "MINI", "name": "stores", "label": "Stores", "meaning": "Counts stores.", "unit": "count",
              "period_type": "Q", "where_reported": "press_release"}


class Registered:
    def __init__(self) -> None:
        self.tools = {}

    def add_tool(self, tool, description):
        self.tools[tool.__name__] = tool


class RunRequest:
    headers = {RUN_HEADER: "7:agent"}


def test_a_refused_kpi_returns_every_reason():
    kpis = RecordingOperations()
    kpis.failure = KpiRefused(["first reason", "second reason"])

    async def calling():
        async with Client(tool_server(operations_with(kpis=kpis))) as client:
            return (await client.call_tool("define_kpi", DEFINITION)).structured_content

    assert anyio.run(calling) == {"error": "first reason; second reason",
                                  "reasons": ["first reason", "second reason"]}


def test_the_kpi_writing_tools_ask_the_run_scope():
    server, scope = Registered(), RecordingRunScope()
    kpi_tools.register(server, RecordingOperations(), run_gate(scope, RUN_HEADER))

    asked = {}
    for name, tool in server.tools.items():
        scope.asked.clear()
        tool(mcp_request=RunRequest(), company="MINI")
        asked[name] = [each["company"] for each in scope.asked]

    assert asked == {"define_kpi": ["MINI"], "record_kpi_value": ["MINI"], "list_kpis": []}
