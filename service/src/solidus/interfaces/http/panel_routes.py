from typing import Annotated

from fastapi import APIRouter, Body, Path, Query
from pydantic import StrictInt

from solidus.interfaces.http.answers import answer, described, Result
from solidus.interfaces.http.panel_models import LayoutAnswer, PanelAnswer, PanelDataAnswer, PanelLinesAnswer, RemovedAnswer
from solidus.interfaces.http.template_models import (
    CreatedTemplateAnswer,
    DeletedTemplateAnswer,
    SavedTemplateAnswer,
    TemplateAnswer,
    TemplateListAnswer,
)
from solidus.interfaces.wire.facade import descriptions
from solidus.panels.ports.facade import PanelOperations

COMPANY_PATH = "/companies/{ticker}"
TEMPLATES_PATH = "/layout-templates"

Company = Annotated[str, Path(description=descriptions.COMPANY)]
PanelNumber = Annotated[int, Path(alias="id", description=descriptions.PANEL_ID)]
Panel = Annotated[dict, Body(description=descriptions.PANEL)]
PanelOrder = Annotated[list[StrictInt] | None, Body(description=descriptions.PANEL_ORDER)]
Arrangement = Annotated[list[dict] | None, Body(description=descriptions.ARRANGEMENT)]
Reset = Annotated[bool, Body(description=descriptions.LAYOUT_RESET)]
TemplateNumber = Annotated[int, Path(alias="id", description=descriptions.TEMPLATE_ID)]
TemplateName = Annotated[str, Body(description=descriptions.TEMPLATE_NAME)]
NewName = Annotated[str | None, Body(description=descriptions.TEMPLATE_NAME)]
SavedName = Annotated[str, Body(embed=True, description=descriptions.TEMPLATE_NAME)]
CopyOf = Annotated[int | None, Body(description=descriptions.TEMPLATE_COPY_OF)]
IsDefault = Annotated[bool | None, Body(description=descriptions.TEMPLATE_IS_DEFAULT)]
TemplateOrder = Annotated[list[StrictInt] | None, Body(description=descriptions.TEMPLATE_ORDER)]
TemplatePanels = Annotated[list[dict] | None, Body(description=descriptions.TEMPLATE_PANELS)]
ChosenTemplate = Annotated[int, Body(embed=True, description=descriptions.TEMPLATE_ID)]


def build_router(operations: PanelOperations) -> APIRouter:
    router = APIRouter()

    @router.get(f"{COMPANY_PATH}/layout", response_model=LayoutAnswer, **described(descriptions.COMPANY_LAYOUT))
    def company_layout(
        ticker: Company,
        limit: Annotated[int, Query(description=descriptions.LAYOUT_LIMIT)] = 100,
        offset: Annotated[int, Query(description=descriptions.LAYOUT_OFFSET)] = 0,
    ) -> Result:
        return answer("company_layout", lambda: operations.company_layout(ticker=ticker, limit=limit, offset=offset))

    @router.put(f"{COMPANY_PATH}/layout", response_model=LayoutAnswer, **described(descriptions.ARRANGE_LAYOUT))
    def arrange_layout(ticker: Company, order: PanelOrder = None, panels: Arrangement = None,
                       reset: Reset = False) -> Result:
        return answer("arrange_layout", lambda: operations.arrange_layout(
            ticker=ticker, order=order, panels=panels, reset=reset))

    @router.get(f"{COMPANY_PATH}/layout/lines", response_model=PanelLinesAnswer,
                **described(descriptions.LIST_PANEL_LINES))
    def list_panel_lines(
        ticker: Company,
        limit: Annotated[int, Query(description=descriptions.PANEL_LINES_LIMIT)] = 1000,
    ) -> Result:
        return answer("list_panel_lines", lambda: operations.list_panel_lines(ticker=ticker, limit=limit))

    @router.get(f"{COMPANY_PATH}/panels/{{id}}/data", response_model=PanelDataAnswer, response_model_exclude_unset=True,
                **described(descriptions.PANEL_DATA))
    def panel_data(
        ticker: Company,
        panel_id: PanelNumber,
        period_type: Annotated[str, Query(description=descriptions.PANEL_PERIOD_TYPE)] = "FY",
        limit: Annotated[int, Query(description=descriptions.PANEL_PERIODS)] = 40,
    ) -> Result:
        return answer("panel_data", lambda: operations.panel_data(
            ticker=ticker, panel_id=panel_id, period_type=period_type, limit=limit))

    @router.post(f"{COMPANY_PATH}/panels", response_model=PanelAnswer, **described(descriptions.SAVE_PANEL))
    def save_panel(ticker: Company, panel: Panel) -> Result:
        return answer("save_panel", lambda: operations.save_panel(ticker=ticker, panel=panel))

    @router.put(f"{COMPANY_PATH}/panels/{{id}}", response_model=PanelAnswer,
                **described(descriptions.REPLACE_PANEL))
    def replace_panel(ticker: Company, panel_id: PanelNumber, panel: Panel) -> Result:
        return answer("replace_panel", lambda: operations.replace_panel(
            ticker=ticker, panel_id=panel_id, panel=panel))

    @router.delete(f"{COMPANY_PATH}/panels/{{id}}", response_model=RemovedAnswer,
                   **described(descriptions.REMOVE_PANEL))
    def remove_panel(ticker: Company, panel_id: PanelNumber) -> Result:
        return answer("remove_panel", lambda: operations.remove_panel(ticker=ticker, panel_id=panel_id))

    @router.get(TEMPLATES_PATH, response_model=TemplateListAnswer, **described(descriptions.LIST_LAYOUT_TEMPLATES))
    def list_layout_templates(
        limit: Annotated[int, Query(description=descriptions.TEMPLATE_LIMIT)] = 50,
        offset: Annotated[int, Query(description=descriptions.TEMPLATE_OFFSET)] = 0,
    ) -> Result:
        return answer("list_layout_templates", lambda: operations.list_layout_templates(limit=limit, offset=offset))

    @router.get(f"{TEMPLATES_PATH}/{{id}}", response_model=TemplateAnswer, **described(descriptions.LAYOUT_TEMPLATE))
    def layout_template(template_id: TemplateNumber) -> Result:
        return answer("layout_template", lambda: operations.layout_template(template_id=template_id))

    @router.post(TEMPLATES_PATH, response_model=CreatedTemplateAnswer,
                 **described(descriptions.CREATE_LAYOUT_TEMPLATE))
    def create_layout_template(name: TemplateName, copy_of: CopyOf = None) -> Result:
        return answer("create_layout_template", lambda: operations.create_layout_template(name=name, copy_of=copy_of))

    @router.put(f"{TEMPLATES_PATH}/{{id}}", response_model=TemplateAnswer,
                **described(descriptions.UPDATE_LAYOUT_TEMPLATE))
    def update_layout_template(template_id: TemplateNumber, name: NewName = None, is_default: IsDefault = None,
                               order: TemplateOrder = None, panels: TemplatePanels = None) -> Result:
        return answer("update_layout_template", lambda: operations.update_layout_template(
            template_id=template_id, name=name, is_default=is_default, order=order, panels=panels))

    @router.delete(f"{TEMPLATES_PATH}/{{id}}", response_model=DeletedTemplateAnswer,
                   **described(descriptions.DELETE_LAYOUT_TEMPLATE))
    def delete_layout_template(template_id: TemplateNumber) -> Result:
        return answer("delete_layout_template", lambda: operations.delete_layout_template(template_id=template_id))

    @router.put(f"{COMPANY_PATH}/layout-template", response_model=LayoutAnswer,
                **described(descriptions.CHOOSE_LAYOUT_TEMPLATE))
    def choose_layout_template(ticker: Company, template_id: ChosenTemplate) -> Result:
        return answer("choose_layout_template", lambda: operations.choose_layout_template(
            ticker=ticker, template_id=template_id))

    @router.post(f"{COMPANY_PATH}/layout/save-as-template", response_model=SavedTemplateAnswer,
                 **described(descriptions.SAVE_LAYOUT_AS_TEMPLATE))
    def save_layout_as_template(ticker: Company, name: SavedName) -> Result:
        return answer("save_layout_as_template", lambda: operations.save_layout_as_template(ticker=ticker, name=name))

    return router
