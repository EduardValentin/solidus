import re
from collections.abc import Callable, Mapping
from dataclasses import dataclass

from solidus.interfaces.mcp.answers import answer, Result
from solidus.kernel.facade import calling_run, RunCaller
from solidus.runs.ports.facade import OutsideRunScope, RunScopeOperations

_CALLER = re.compile(r"([1-9][0-9]{0,17}):(\S+)")


@dataclass(frozen=True)
class ToolScope:
    """What a tool does to the data, which decides what a run may do with it."""

    company_parameter: str | None = None
    owner_only: bool = False
    agents_only: bool = False


READS = ToolScope()
OWNER_ONLY = ToolScope(owner_only=True)
FROM_A_RUN = ToolScope(agents_only=True)


def writes(parameter: str) -> ToolScope:
    """A tool that writes to the company its `parameter` names."""
    return ToolScope(company_parameter=parameter)


class RunGate:
    """Every tool call passes here. A call that carries the run header is held to what its run may do."""

    def __init__(self, run_scope: RunScopeOperations, run_header: str) -> None:
        self._run_scope = run_scope
        self._run_header = run_header

    def call(self, name: str, scope: ToolScope, headers: Mapping[str, str] | None, arguments: Mapping[str, object],
             tool: Callable[..., Result]) -> Result:
        return answer(name, lambda: self._checked(name, scope, headers, arguments, tool))

    def _checked(self, name: str, scope: ToolScope, headers: Mapping[str, str] | None,
                 arguments: Mapping[str, object], tool: Callable[..., Result]) -> Result:
        caller = self._caller(headers)
        if caller is None:
            if scope.agents_only:
                raise OutsideRunScope(f"{name} can only be called by an agent inside a run")
            return tool(**arguments)
        if scope.owner_only:
            raise OutsideRunScope(f"{name} cannot be called from inside a run")
        if scope.company_parameter is not None:
            self._run_scope.allow_write(run_id=caller.run_id, step=caller.step,
                                        company=arguments[scope.company_parameter])
        token = calling_run.set(caller)
        try:
            return tool(**arguments)
        finally:
            calling_run.reset(token)

    def _caller(self, headers: Mapping[str, str] | None) -> RunCaller | None:
        value = None if headers is None else headers.get(self._run_header)
        if value is None:
            return None
        match = _CALLER.fullmatch(value)
        if match is None:
            raise ValueError(f"the {self._run_header} header must be <run id>:<step key>, such as 12:agent")
        return RunCaller(int(match[1]), match[2])


def run_gate(run_scope: RunScopeOperations, run_header: str) -> RunGate:
    return RunGate(run_scope, run_header)
