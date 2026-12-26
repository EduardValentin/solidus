from typing import Annotated

from mcp.server import MCPServer
from pydantic import Field, StrictInt

from solidus.interfaces.mcp.answers import answer, Result
from solidus.interfaces.mcp.registration import tool_registration
from solidus.interfaces.mcp.run_scope import OWNER_ONLY, READS, RunGate, writes
from solidus.interfaces.wire.facade import descriptions
from solidus.panels.ports.facade import PanelOperations

Company = Annotated[str, Field(description=descriptions.COMPANY)]
PanelNumber = Annotated[int, Field(description=descriptions.PANEL_ID)]
Panel = Annotated[dict, Field(description=descriptions.PANEL)]
PanelOrder = Annotated[list[StrictInt] | None, Field(description=descriptions.PANEL_ORDER)]
Arrangement = Annotated[list[dict] | None, Field(description=descriptions.ARRANGEMENT)]
Reset = Annotated[bool, Field(description=descriptions.LAYOUT_RESET)]
TemplateNumber = Annotated[int, Field(description=descriptions.TEMPLATE_ID)]
TemplateName = Annotated[str, Field(description=descriptions.TEMPLATE_NAME)]
NewName = Annotated[str | None, Field(description=descriptions.TEMPLATE_NAME)]
CopyOf = Annotated[int | None, Field(description=descriptions.TEMPLATE_COPY_OF)]
IsDefault = Annotated[bool | None, Field(description=descriptions.TEMPLATE_IS_DEFAULT)]
TemplateOrder = Annotated[list[StrictInt] | None, Field(description=descriptions.TEMPLATE_ORDER)]
TemplatePanels = Annotated[list[dict] | None, Field(description=descriptions.TEMPLATE_PANELS)]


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
    def arrange_layout(ticker: Company, order: PanelOrder = None, panels: Arrangement = None,
                       reset: Reset = False) -> Result:
        return answer("arrange_layout", lambda: operations.arrange_layout(
            ticker=ticker, order=order, panels=panels, reset=reset))

    @described(descriptions.LIST_PANEL_LINES, scope=READS)
    def list_panel_lines(
        ticker: Company,
        limit: Annotated[int, Field(description=descriptions.PANEL_LINES_LIMIT)] = 1000,
    ) -> Result:
        return answer("list_panel_lines", lambda: operations.list_panel_lines(ticker=ticker, limit=limit))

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

    @described(descriptions.LIST_LAYOUT_TEMPLATES, scope=READS)
    def list_layout_templates(
        limit: Annotated[int, Field(description=descriptions.TEMPLATE_LIMIT)] = 50,
        offset: Annotated[int, Field(description=descriptions.TEMPLATE_OFFSET)] = 0,
    ) -> Result:
        return answer("list_layout_templates", lambda: operations.list_layout_templates(limit=limit, offset=offset))

    @described(descriptions.LAYOUT_TEMPLATE, scope=READS)
    def layout_template(template_id: TemplateNumber) -> Result:
        return answer("layout_template", lambda: operations.layout_template(template_id=template_id))

    @described(descriptions.CREATE_LAYOUT_TEMPLATE, scope=OWNER_ONLY)
    def create_layout_template(name: TemplateName, copy_of: CopyOf = None) -> Result:
        return answer("create_layout_template", lambda: operations.create_layout_template(name=name, copy_of=copy_of))

    @described(descriptions.UPDATE_LAYOUT_TEMPLATE, scope=OWNER_ONLY)
    def update_layout_template(template_id: TemplateNumber, name: NewName = None, is_default: IsDefault = None,
                               order: TemplateOrder = None, panels: TemplatePanels = None) -> Result:
        return answer("update_layout_template", lambda: operations.update_layout_template(
            template_id=template_id, name=name, is_default=is_default, order=order, panels=panels))

    @described(descriptions.DELETE_LAYOUT_TEMPLATE, scope=OWNER_ONLY)
    def delete_layout_template(template_id: TemplateNumber) -> Result:
        return answer("delete_layout_template", lambda: operations.delete_layout_template(template_id=template_id))

    @described(descriptions.CHOOSE_LAYOUT_TEMPLATE, scope=OWNER_ONLY)
    def choose_layout_template(ticker: Company, template_id: TemplateNumber) -> Result:
        return answer("choose_layout_template", lambda: operations.choose_layout_template(
            ticker=ticker, template_id=template_id))

    @described(descriptions.SAVE_LAYOUT_AS_TEMPLATE, scope=OWNER_ONLY)
    def save_layout_as_template(ticker: Company, name: TemplateName) -> Result:
        return answer("save_layout_as_template", lambda: operations.save_layout_as_template(ticker=ticker, name=name))
