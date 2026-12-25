from typing import Annotated

from fastapi import APIRouter, Path, Query

from solidus.interfaces.http.answers import answer, described, Result
from solidus.interfaces.http.kpi_models import (
    KpiDefine,
    KpiDefinitionAnswer,
    KpiList,
    KpisReadByRule,
    KpiValueRecord,
    RecordedKpiValue,
)
from solidus.interfaces.wire.facade import descriptions
from solidus.kpis.ports.facade import KpiOperations

Company = Annotated[str, Path(description=descriptions.COMPANY)]
Name = Annotated[str, Path(description=descriptions.KPI_NAME)]


def build_router(operations: KpiOperations) -> APIRouter:
    router = APIRouter()

    @router.put("/companies/{ticker}/kpis/{name}", response_model=KpiDefinitionAnswer,
                **described(descriptions.DEFINE_KPI))
    def define_kpi(ticker: Company, name: Name, request: KpiDefine) -> Result:
        return answer("define_kpi", lambda: operations.define_kpi(company=ticker, name=name, **request.model_dump()))

    @router.post("/companies/{ticker}/kpis/{name}/values", response_model=RecordedKpiValue,
                 **described(descriptions.RECORD_KPI_VALUE))
    def record_kpi_value(ticker: Company, name: Name, request: KpiValueRecord) -> Result:
        return answer("record_kpi_value", lambda: operations.record_kpi_value(
            company=ticker, name=name, **request.model_dump()))

    @router.post("/companies/{ticker}/kpis/read-by-rule", response_model=KpisReadByRule,
                 **described(descriptions.READ_KPIS_BY_RULE))
    def read_kpis_by_rule(ticker: Company) -> Result:
        return answer("read_kpis_by_rule", lambda: operations.read_kpis_by_rule(company=ticker))

    @router.get("/companies/{ticker}/kpis", response_model=KpiList, **described(descriptions.LIST_KPIS))
    def list_kpis(
        ticker: Company,
        limit: Annotated[int, Query(description=descriptions.KPI_LIMIT)] = 50,
        offset: Annotated[int, Query(description=descriptions.KPI_OFFSET)] = 0,
    ) -> Result:
        return answer("list_kpis", lambda: operations.list_kpis(company=ticker, limit=limit, offset=offset))

    return router
