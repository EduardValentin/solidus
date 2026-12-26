from typing import Annotated, TypedDict

from mcp.server import MCPServer
from pydantic import Field

from solidus.interfaces.mcp.answers import answer, Result
from solidus.interfaces.mcp.registration import tool_registration
from solidus.interfaces.mcp.run_scope import READS, RunGate, writes
from solidus.interfaces.wire.facade import descriptions
from solidus.research_items.ports.facade import ResearchOperations

Company = Annotated[str, Field(description=descriptions.COMPANY)]
Target = Annotated[str, Field(description=descriptions.JUDGMENT_TARGET)]


class SourceArgument(TypedDict, total=False):
    kind: Annotated[str, Field(description=descriptions.SOURCE_KIND)]
    ref: Annotated[str, Field(description=descriptions.SOURCE_REF)]
    note: Annotated[str, Field(description=descriptions.SOURCE_NOTE)]


def register(server: MCPServer, operations: ResearchOperations, gate: RunGate) -> None:
    described = tool_registration(server, gate)

    @described(descriptions.SAVE_SECTION, scope=writes("company"))
    def save_section(
        company: Company,
        key: Annotated[str, Field(description=descriptions.SECTION_KEY)],
        body: Annotated[str, Field(description=descriptions.SECTION_BODY)],
    ) -> Result:
        return answer("save_section", lambda: operations.save_section(company=company, key=key, body=body))

    @described(descriptions.SAVE_JUDGMENT, scope=writes("company"))
    def save_judgment(
        company: Company,
        target: Target,
        level: Annotated[str, Field(description=descriptions.JUDGMENT_LEVEL)],
        text: Annotated[str, Field(description=descriptions.JUDGMENT_TEXT)],
        sources: Annotated[list[SourceArgument], Field(description=descriptions.JUDGMENT_SOURCES)],
    ) -> Result:
        return answer("save_judgment", lambda: operations.save_judgment(
            company=company, target=target, level=level, text=text, sources=sources))

    @described(descriptions.CONFIRM_JUDGMENT, scope=writes("company"))
    def confirm_judgment(company: Company, target: Target) -> Result:
        return answer("confirm_judgment", lambda: operations.confirm_judgment(company=company, target=target))

    @described(descriptions.READ_RESEARCH, scope=READS)
    def read_research(
        company: Company,
        include_text: Annotated[bool, Field(description=descriptions.INCLUDE_TEXT)] = False,
        limit: Annotated[int, Field(description=descriptions.RESEARCH_LIMIT)] = 50,
        offset: Annotated[int, Field(description=descriptions.OFFSET)] = 0,
    ) -> Result:
        return answer("read_research", lambda: operations.read_research(
            company=company, include_text=include_text, limit=limit, offset=offset))

    @described(descriptions.READ_RESEARCH_ITEM, scope=READS)
    def read_research_item(
        company: Company, item: Annotated[str, Field(description=descriptions.RESEARCH_ITEM)],
    ) -> Result:
        return answer("read_research_item", lambda: operations.read_research_item(company=company, item=item))

    @described(descriptions.SAVE_VERDICT, scope=writes("company"))
    def save_verdict(
        company: Company,
        business_fundamentals: Annotated[str, Field(description=descriptions.BUSINESS_FUNDAMENTALS)],
        management: Annotated[str, Field(description=descriptions.VERDICT_MANAGEMENT)],
        body: Annotated[str, Field(description=descriptions.VERDICT_BODY)],
    ) -> Result:
        return answer("save_verdict", lambda: operations.save_verdict(
            company=company, business_fundamentals=business_fundamentals, management=management, body=body))

    @described(descriptions.READ_VERDICT, scope=READS)
    def read_verdict(company: Company) -> Result:
        return answer("read_verdict", lambda: operations.read_verdict(company=company))
