import asyncio
import json
from collections.abc import AsyncIterator
from typing import Annotated

from fastapi import APIRouter, Header, Path, Query, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import JSONResponse, StreamingResponse

from solidus.interfaces.http.answers import answer, described, Result
from solidus.interfaces.http.run_models import Run, RunContinue, RunEventList, RunKindList, RunList, RunStart
from solidus.interfaces.wire.facade import descriptions
from solidus.runs.ports.facade import ACTIVE_STATUSES, RunOperations

POLL_SECONDS = 1.0
EVENTS_PER_READ = 500

RunId = Annotated[int, Path(description=descriptions.RUN_ID)]
After = Annotated[int, Query(description=descriptions.EVENTS_AFTER)]


def build_router(operations: RunOperations) -> APIRouter:
    router = APIRouter()

    @router.post("/runs", response_model=Run, **described(descriptions.START_RUN))
    def start_run(request: RunStart) -> Result:
        return answer("start_run", lambda: operations.start_run(
            kind=request.kind, company=request.company, request=request.request, budget_usd=request.budget_usd))

    @router.get("/runs/{run_id}", response_model=Run, **described(descriptions.RUN))
    def run(run_id: RunId) -> Result:
        return answer("run", lambda: operations.run(run_id=run_id))

    @router.get("/runs", response_model=RunList, **described(descriptions.LIST_RUNS))
    def list_runs(
        company: Annotated[str | None, Query(description=descriptions.RUN_COMPANY_FILTER)] = None,
        kind: Annotated[str | None, Query(description=descriptions.RUN_KIND_FILTER)] = None,
        active: Annotated[bool, Query(description=descriptions.ACTIVE_RUNS)] = False,
        limit: Annotated[int, Query(description=descriptions.RUN_LIMIT)] = 20,
        offset: Annotated[int, Query(description=descriptions.OFFSET)] = 0,
    ) -> Result:
        return answer("list_runs", lambda: operations.list_runs(
            company=company, kind=kind, active=active, limit=limit, offset=offset))

    @router.get("/run-kinds", response_model=RunKindList, **described(descriptions.LIST_RUN_KINDS))
    def list_run_kinds() -> Result:
        return answer("list_run_kinds", operations.list_run_kinds)

    @router.get("/runs/{run_id}/events", response_model=RunEventList, **described(descriptions.RUN_EVENTS))
    def run_events(
        run_id: RunId, after: After = 0,
        limit: Annotated[int, Query(description=descriptions.EVENT_LIMIT)] = 200,
    ) -> Result:
        return answer("run_events", lambda: operations.run_events(run_id=run_id, after=after, limit=limit))

    @router.post("/runs/{run_id}/cancel", response_model=Run, **described(descriptions.CANCEL_RUN))
    def cancel_run(run_id: RunId) -> Result:
        return answer("cancel_run", lambda: operations.cancel_run(run_id=run_id))

    @router.post("/runs/{run_id}/continue", response_model=Run, **described(descriptions.CONTINUE_RUN))
    def continue_run(run_id: RunId, request: RunContinue) -> Result:
        return answer("continue_run", lambda: operations.continue_run(run_id=run_id, budget_usd=request.budget_usd))

    @router.get("/runs/{run_id}/events/stream", response_class=StreamingResponse,
                **described(descriptions.STREAM_RUN_EVENTS))
    async def stream_run_events(
        request: Request, run_id: RunId, after: After = 0,
        last_event_id: Annotated[int | None, Header()] = None,
    ) -> StreamingResponse:
        found = await run_in_threadpool(answer, "run", lambda: operations.run(run_id=run_id))
        if isinstance(found, JSONResponse):
            return found
        start = after if last_event_id is None else last_event_id
        return StreamingResponse(_followed(operations, request, run_id, start), media_type="text/event-stream",
                                 headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})

    return router


async def _followed(operations: RunOperations, request: Request, run_id: int, after: int) -> AsyncIterator[str]:
    while not await request.is_disconnected():
        # Read before the events: a run that has ended has its last event stored
        run = await run_in_threadpool(operations.run, run_id=run_id)
        read = await run_in_threadpool(operations.run_events, run_id=run_id, after=after, limit=EVENTS_PER_READ)
        for event in read["events"]:
            after = event["seq"]
            yield f"id: {after}\nevent: {event['kind']}\ndata: {json.dumps(event)}\n\n"
        if read["more"]:
            continue
        if run["status"] not in ACTIVE_STATUSES:
            yield "event: end\ndata: {}\n\n"
            return
        await asyncio.sleep(POLL_SECONDS)
