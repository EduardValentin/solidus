from dataclasses import dataclass

from solidus.runs.ports.facade import AgentDefinitions, AgentRunner, RunStore


@dataclass(frozen=True)
class EnginePorts:
    runs: RunStore
    runner: AgentRunner
    definitions: AgentDefinitions
    parallel_steps: int
