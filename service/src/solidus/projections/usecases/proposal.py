from solidus.kernel.facade import PROJECTION_CASES
from solidus.projections.ports.facade import ProjectionStore
from solidus.projections.usecases.saving import assumptions_of


def proposal_problems(store: ProjectionStore, company: str) -> list[str]:
    """What an agent's proposal still lacks. The owner may save any valid tree, so saving asks none of this."""
    held = store.stored(company)
    if held is None:
        return ["no projection is stored"]
    problems = [f"the {case} case has no values" for case in PROJECTION_CASES if case not in held.values]
    if held.lens is None:
        problems.append("the projection has no lens")
    if held.rationale is None:
        problems.append("the projection has no rationale")
    problems += [f"{name} has no basis" for name in assumptions_of(held.tree) if name not in held.basis]
    if any(node.name == "revenue" and node.formula is None for node in held.tree.nodes):
        problems.append("revenue is typed in; compute it from the figures that drive it")
    if not any(node.formula is None and node.reported is not None for node in held.tree.nodes):
        problems.append("no assumption is tracked against a reported figure; link at least one with reported")
    return problems
