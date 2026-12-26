from dataclasses import replace

from fakes import InMemoryProjectionStore
from port_contracts.projection_store import ALFA, LATER, projection, save
from solidus.projections.usecases.facade import ProjectionVerdictInputs


def inputs_of(saved):
    store = InMemoryProjectionStore()
    save(store, saved)
    return ProjectionVerdictInputs(store).inputs(ALFA)


def test_the_inputs_carry_state_lens_and_the_three_returns():
    saved = replace(projection(ALFA, cases=("bear", "base")), settled_at=LATER, lens="quality")

    inputs = inputs_of(saved)

    assert (inputs.state, inputs.lens) == ("settled", "quality")
    assert (inputs.settled_at, inputs.changed_at) == (LATER, saved.changed_at)
    assert dict(inputs.returns) == {
        "bull": None,
        "base": saved.results["base"].yearly_return_pct,
        "bear": saved.results["bear"].yearly_return_pct,
    }


def test_no_projection_gives_none():
    assert ProjectionVerdictInputs(InMemoryProjectionStore()).inputs(ALFA) is None
