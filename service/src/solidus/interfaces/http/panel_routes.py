from typing import Annotated

from fastapi import APIRouter, Body, Path, Query
from pydantic import StrictInt

from solidus.interfaces.http.answers import answer, described, Result
from solidus.interfaces.http.panel_models import LayoutAnswer, PanelAnswer, PanelDataAnswer, PanelLinesAnswer, RemovedAnswer
from solidus.interfaces.wire.facade import descriptions
from solidus.panels.ports.facade import PanelOperations

COMPANY_PATH = "/companies/{ticker}"

Company = Annotated[str, Path(description=descriptions.COMPANY)]
PanelNumber = Annotated[int, Path(alias="id", description=descriptions.PANEL_ID)]
Panel = Annotated[dict, Body(description=descriptions.PANEL)]
PanelOrder = Annotated[list[StrictInt] | None, Body(description=descriptions.PANEL_ORDER)]
Arrangement = Annotated[list[dict] | None, Body(description=descriptions.ARRANGEMENT)]
Reset = Annotated[bool, Body(description=descriptions.LAYOUT_RESET)]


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

    @router.get(f"{COMPANY_PATH}/panels/{{id}}/data", response_model=PanelDataAnswer,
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

    return router
