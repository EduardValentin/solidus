from typing import Annotated, Any

from mcp.server import MCPServer
from pydantic import Field

from solidus.interfaces.mcp.answers import answer, Result
from solidus.interfaces.mcp.registration import tool_registration
from solidus.interfaces.mcp.run_scope import FROM_A_RUN, OWNER_ONLY, READS, RunGate, writes
from solidus.interfaces.wire.facade import descriptions
from solidus.kernel.facade import calling_run
from solidus.runs.ports.facade import RunOperations, RunScopeOperations

RunId = Annotated[int, Field(description=descriptions.RUN_ID)]


def register(server: MCPServer, operations: RunOperations, run_scope: RunScopeOperations, gate: RunGate) -> None:
    described = tool_registration(server, gate)

    @described(descriptions.START_RUN, scope=writes("company"))
    def start_run(
        kind: Annotated[str, Field(description=descriptions.RUN_KIND)],
        company: Annotated[str, Field(description=descriptions.COMPANY)],
        request: Annotated[dict[str, Any], Field(description=descriptions.RUN_REQUEST)],
        budget_usd: Annotated[float | None, Field(description=descriptions.RUN_BUDGET)] = None,
    ) -> Result:
        return answer("start_run", lambda: operations.start_run(
            kind=kind, company=company, request=request, budget_usd=budget_usd))

    @described(descriptions.RUN, scope=READS)
    def run(run_id: RunId) -> Result:
        return answer("run", lambda: operations.run(run_id=run_id))

    @described(descriptions.LIST_RUNS, scope=READS)
    def list_runs(
        company: Annotated[str | None, Field(description=descriptions.RUN_COMPANY_FILTER)] = None,
        kind: Annotated[str | None, Field(description=descriptions.RUN_KIND_FILTER)] = None,
        active: Annotated[bool, Field(description=descriptions.ACTIVE_RUNS)] = False,
        limit: Annotated[int, Field(description=descriptions.RUN_LIMIT)] = 20,
        offset: Annotated[int, Field(description=descriptions.OFFSET)] = 0,
    ) -> Result:
        return answer("list_runs", lambda: operations.list_runs(
            company=company, kind=kind, active=active, limit=limit, offset=offset))

    @described(descriptions.LIST_RUN_KINDS, scope=READS)
    def list_run_kinds() -> Result:
        return answer("list_run_kinds", operations.list_run_kinds)

    @described(descriptions.RUN_EVENTS, scope=READS)
    def run_events(
        run_id: RunId,
        after: Annotated[int, Field(description=descriptions.EVENTS_AFTER)] = 0,
        limit: Annotated[int, Field(description=descriptions.EVENT_LIMIT)] = 200,
    ) -> Result:
        return answer("run_events", lambda: operations.run_events(run_id=run_id, after=after, limit=limit))

    @described(descriptions.CANCEL_RUN, scope=OWNER_ONLY)
    def cancel_run(run_id: RunId) -> Result:
        return answer("cancel_run", lambda: operations.cancel_run(run_id=run_id))

    @described(descriptions.CONTINUE_RUN, scope=OWNER_ONLY)
    def continue_run(
        run_id: RunId,
        budget_usd: Annotated[float | None, Field(description=descriptions.RUN_FURTHER_BUDGET)] = None,
    ) -> Result:
        return answer("continue_run", lambda: operations.continue_run(run_id=run_id, budget_usd=budget_usd))

    @described(descriptions.REPORT_FINDINGS, scope=FROM_A_RUN)
    def report_findings(findings: Annotated[list[str], Field(description=descriptions.FINDINGS)]) -> Result:
        caller = calling_run.get()
        return answer("report_findings", lambda: run_scope.report_findings(
            run_id=caller.run_id, step=caller.step, findings=findings))
