from typing import Annotated

from mcp.server import MCPServer
from pydantic import Field

from solidus.interfaces.mcp.answers import answer, Result
from solidus.interfaces.mcp.registration import tool_registration
from solidus.interfaces.mcp.run_scope import OWNER_ONLY, READS, RunGate, writes
from solidus.interfaces.wire.facade import descriptions
from solidus.panels.ports.facade import PanelOperations

Company = Annotated[str, Field(description=descriptions.COMPANY)]
PanelNumber = Annotated[int, Field(description=descriptions.PANEL_ID)]
Panel = Annotated[dict, Field(description=descriptions.PANEL)]
Arrangement = Annotated[list[dict], Field(description=descriptions.ARRANGEMENT)]


def register(server: MCPServer, operations: PanelOperations, gate: RunGate) -> None:
    described = tool_registration(server, gate)

    @described(descriptions.COMPANY_LAYOUT, scope=READS)
    def company_layout(
        ticker: Company,
        limit: Annotated[int, Field(description=descriptions.LAYOUT_LIMIT)] = 100,
        offset: Annotated[int, Field(description=descriptions.LAYOUT_OFFSET)] = 0,
    ) -> Result:
        return answer("company_layout", lambda: operations.company_layout(ticker=ticker, limit=limit, offset=offset))

    @described(descriptions.ARRANGE_LAYOUT, scope=OWNER_ONLY)
    def arrange_layout(ticker: Company, panels: Arrangement) -> Result:
        return answer("arrange_layout", lambda: operations.arrange_layout(ticker=ticker, panels=panels))

    @described(descriptions.PANEL_DATA, scope=READS)
    def panel_data(
        ticker: Company,
        panel_id: PanelNumber,
        period_type: Annotated[str, Field(description=descriptions.PANEL_PERIOD_TYPE)] = "FY",
        limit: Annotated[int, Field(description=descriptions.PANEL_PERIODS)] = 40,
    ) -> Result:
        return answer("panel_data", lambda: operations.panel_data(
            ticker=ticker, panel_id=panel_id, period_type=period_type, limit=limit))

    @described(descriptions.SAVE_PANEL, scope=writes("ticker"))
    def save_panel(ticker: Company, panel: Panel) -> Result:
        return answer("save_panel", lambda: operations.save_panel(ticker=ticker, panel=panel))

    @described(descriptions.REPLACE_PANEL, scope=writes("ticker"))
    def replace_panel(ticker: Company, panel_id: PanelNumber, panel: Panel) -> Result:
        return answer("replace_panel", lambda: operations.replace_panel(
            ticker=ticker, panel_id=panel_id, panel=panel))

    @described(descriptions.REMOVE_PANEL, scope=writes("ticker"))
    def remove_panel(ticker: Company, panel_id: PanelNumber) -> Result:
        return answer("remove_panel", lambda: operations.remove_panel(ticker=ticker, panel_id=panel_id))
