from typing import Annotated

from fastapi import APIRouter, Path, Query

from solidus.interfaces.http.answers import answer, described, Result
from solidus.interfaces.http.research_models import (
    ConfirmedJudgment,
    JudgmentConfirm,
    JudgmentSave,
    ResearchItem,
    ResearchList,
    SavedItem,
    SavedJudgment,
    SavedVerdict,
    SectionSave,
    Verdict,
    VerdictSave,
)
from solidus.interfaces.wire.facade import descriptions
from solidus.research_items.ports.facade import ResearchOperations

Company = Annotated[str, Path(description=descriptions.COMPANY)]


def build_router(operations: ResearchOperations) -> APIRouter:
    router = APIRouter()

    @router.put("/companies/{ticker}/sections", response_model=SavedItem, **described(descriptions.SAVE_SECTION))
    def save_section(ticker: Company, request: SectionSave) -> Result:
        return answer("save_section", lambda: operations.save_section(
            company=ticker, key=request.key, body=request.body))

    @router.put("/companies/{ticker}/judgments", response_model=SavedJudgment,
                **described(descriptions.SAVE_JUDGMENT))
    def save_judgment(ticker: Company, request: JudgmentSave) -> Result:
        return answer("save_judgment", lambda: operations.save_judgment(
            company=ticker, target=request.target, level=request.level, text=request.text,
            sources=[source.model_dump() for source in request.sources]))

    @router.post("/companies/{ticker}/judgments/confirm", response_model=ConfirmedJudgment,
                 **described(descriptions.CONFIRM_JUDGMENT))
    def confirm_judgment(ticker: Company, request: JudgmentConfirm) -> Result:
        return answer("confirm_judgment", lambda: operations.confirm_judgment(company=ticker, target=request.target))

    @router.get("/companies/{ticker}/research", response_model=ResearchList, response_model_exclude_unset=True,
                **described(descriptions.READ_RESEARCH))
    def read_research(
        ticker: Company,
        include_text: Annotated[bool, Query(description=descriptions.INCLUDE_TEXT)] = False,
        limit: Annotated[int, Query(description=descriptions.RESEARCH_LIMIT)] = 50,
        offset: Annotated[int, Query(description=descriptions.OFFSET)] = 0,
    ) -> Result:
        return answer("read_research", lambda: operations.read_research(
            company=ticker, include_text=include_text, limit=limit, offset=offset))

    @router.get("/companies/{ticker}/research/item", response_model=ResearchItem,
                **described(descriptions.READ_RESEARCH_ITEM))
    def read_research_item(
        ticker: Company, item: Annotated[str, Query(description=descriptions.RESEARCH_ITEM)],
    ) -> Result:
        return answer("read_research_item", lambda: operations.read_research_item(company=ticker, item=item))

    @router.put("/companies/{ticker}/verdict", response_model=SavedVerdict, **described(descriptions.SAVE_VERDICT))
    def save_verdict(ticker: Company, request: VerdictSave) -> Result:
        return answer("save_verdict", lambda: operations.save_verdict(
            company=ticker, business_fundamentals=request.business_fundamentals, management=request.management,
            body=request.body))

    @router.get("/companies/{ticker}/verdict", response_model=Verdict, **described(descriptions.READ_VERDICT))
    def read_verdict(ticker: Company) -> Result:
        return answer("read_verdict", lambda: operations.read_verdict(company=ticker))

    return router
