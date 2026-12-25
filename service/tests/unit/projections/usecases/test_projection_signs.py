from dataclasses import replace

from fakes import InMemoryProjectionStore
from port_contracts.projection_store import ALFA, CHANGED_AT, LATER, projection, save
from solidus.companies.ports.facade import CompanySigns
from solidus.projections.usecases.facade import ProjectionSigns


def signs_of(*saved):
    store = InMemoryProjectionStore()
    for each in saved:
        save(store, each)
    return ProjectionSigns(store).signs(ALFA)


def test_a_settled_projection_gives_the_depth_projected():
    settled = replace(projection(), settled_at=LATER)

    assert signs_of(settled) == CompanySigns("projected", ())
    assert signs_of(replace(settled, settled_at=CHANGED_AT, changed_at=LATER)) == CompanySigns("projected", ())


def test_a_proposed_projection_gives_no_depth():
    assert signs_of(projection()) == CompanySigns(None, ())
    assert signs_of() == CompanySigns(None, ())
