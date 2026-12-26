from collections.abc import Callable, Mapping
from dataclasses import replace
from datetime import datetime

from solidus.kernel.facade import StoredProjection
from solidus.projections.ports.facade import ProjectionStore, ProseCheck
from solidus.projections.usecases.given import basis_problems, reasoning_problems, written_texts
from solidus.projections.usecases.saving import assumptions_of, refuse_any, required_projection


def set_reasoning(store: ProjectionStore, prose: ProseCheck, company: str, now: Callable[[], datetime], *,
                  lens: object, rationale: object, basis: object) -> StoredProjection:
    required_projection(company, store.stored(company))
    # Before the lock: the check builds every table of the company.
    prose_problems = _prose_problems(prose, company, written_texts(rationale, basis))
    with store.writing(company) as writer:
        held = required_projection(company, writer.stored())
        refuse_any([
            *reasoning_problems(lens, rationale, basis),
            *basis_problems(basis, assumptions_of(held.tree)),
            *prose_problems,
        ])
        changed = replace(
            held,
            lens=held.lens if lens is None else lens,
            rationale=held.rationale if rationale is None else rationale,
            basis={**held.basis, **(basis or {})},
            changed_at=now(),
        )
        writer.replace(changed)
    return changed


def _prose_problems(prose: ProseCheck, company: str, texts: Mapping[str, str]) -> list[str]:
    if not texts:
        return []
    found = prose.findings(company, list(texts.values()))
    return [f"{what}: {sentence}" for what, sentences in zip(texts, found, strict=True) for sentence in sentences]
