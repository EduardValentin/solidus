from dataclasses import replace
from datetime import date

import pytest

from fakes import FakeProseCheck, InMemoryProjectionStore, InMemoryStorage
from port_contracts.projection_store import ALFA, BRAV, LATER, projection, save
from solidus.figure_addresses.usecases.facade import FigureService, store_figure_sources
from solidus.kernel.facade import Company, LineItemValue, ProjectionRefused
from solidus.projections.usecases.facade import ProjectionService

NAMES = {ALFA: "Alfa Corp", BRAV: "Bravo Inc"}


def revenue(value):
    return LineItemValue("revenue", "FY", 2027, None, date(2027, 12, 31), value, "resolved", None, "")


def counts(**counted):
    return {"ahead": 0, "on_track": 0, "behind": 0, "no_data": 0, **counted}


def desk(*saved, reported=None, unnamed=()):
    reported = {ALFA: 1000.0, BRAV: 2000.0} if reported is None else reported
    storage = InMemoryStorage()
    company = storage.open()
    for place, (ticker, name) in enumerate(NAMES.items(), start=1):
        if ticker not in unnamed:
            company.upsert_company(Company(ticker, f"000000000{place}", name, "1231"), LATER)
            company.mark_loaded(ticker, LATER)
            if ticker in reported:
                company.replace_values(ticker, [revenue(reported[ticker])])
    store = InMemoryProjectionStore()
    for each in saved:
        save(store, each)
    return ProjectionService(store, storage, FigureService(storage, store_figure_sources), lambda: LATER,
                             FakeProseCheck())


def listed(service, **asked):
    given = {"query": None, "case": None, "status": None, "min_return_pct": None, "limit": 50, "offset": 0}
    return service.list_projections(**{**given, **asked})


def tickers(answer):
    return [each["company"] for each in answer["projections"]]


def return_of(saved, case="base"):
    return saved.results[case].yearly_return_pct


def test_every_company_with_a_projection_is_listed_with_returns_and_counts():
    alfa = projection(ALFA, cases=("bear", "base"))
    brav = replace(projection(BRAV), settled_at=LATER)

    answer = listed(desk(brav, alfa))

    assert (answer["total"], answer["more"]) == (2, 0)
    assert "since the projection's base year. It is on track" in answer["rule"]
    assert answer["projections"][0] == {
        "company": ALFA, "name": "Alfa Corp", "base_fiscal_year": 2026, "state": "proposed", "settled_at": None,
        "cases": [{"case": case, "yearly_return_pct": return_of(alfa, case),
                   "share_price": alfa.results[case].share_price, "counts": counts(on_track=1)}
                  for case in ("base", "bear")]}
    second = answer["projections"][1]
    assert (second["company"], second["settled_at"]) == (BRAV, "2026-12-21T10:00:00+00:00")
    assert second["cases"][0]["counts"] == counts(ahead=1)


def test_the_list_is_narrowed_by_company_case_status_and_return():
    alfa = projection(ALFA, cases=("base", "bull"), net_income=150.0)
    brav = projection(BRAV, net_income=600.0)
    service = desk(alfa, brav)

    assert tickers(listed(service, query="bravo")) == [BRAV]
    assert tickers(listed(service, query="alf")) == [ALFA]
    assert tickers(listed(service, status="on_track")) == [ALFA]
    assert tickers(listed(service, status="ahead", case="base")) == [BRAV]
    assert tickers(listed(service, min_return_pct=return_of(brav))) == [BRAV]
    assert tickers(listed(service, min_return_pct=return_of(alfa))) == [ALFA, BRAV]
    assert tickers(listed(service, case="bull")) == [ALFA, BRAV]
    assert tickers(listed(service, case="bull", min_return_pct=-100.0)) == [ALFA]
    assert tickers(listed(service, case="bull", status="on_track")) == [ALFA]


def test_the_list_says_how_many_more_there_are():
    service = desk(projection(ALFA), projection(BRAV))

    first = listed(service, limit=1)
    last = listed(service, limit=1, offset=1)
    beyond = listed(service, offset=5)

    assert (tickers(first), first["total"], first["more"]) == ([ALFA], 2, 1)
    assert (tickers(last), last["total"], last["more"]) == ([BRAV], 2, 0)
    assert (tickers(beyond), beyond["total"], beyond["more"]) == ([], 2, 0)


def test_an_unknown_status_is_refused_with_the_allowed_values():
    with pytest.raises(ProjectionRefused) as refused:
        listed(desk(), status="late", case="middle", limit=201, offset=-1)

    assert refused.value.reasons == (
        "middle is not a case; use one of bull, base, bear",
        "late is not a status; use one of ahead, on_track, behind, no_data",
        "limit must be from 1 to 200",
        "offset must be 0 or more",
    )


def test_one_projection_that_cannot_be_tracked_does_not_fail_the_list():
    service = desk(projection(ALFA), projection(BRAV), reported={ALFA: 1000.0})

    answer = listed(service)

    assert [each["cases"][0]["counts"] for each in answer["projections"]] == [counts(on_track=1), counts(no_data=1)]


def test_a_company_the_store_no_longer_names_is_listed_by_its_ticker():
    answer = listed(desk(projection(BRAV), unnamed=(BRAV,)), query="brav")

    assert [(each["company"], each["name"]) for each in answer["projections"]] == [(BRAV, BRAV)]
    assert answer["projections"][0]["cases"][0]["counts"] == counts(no_data=1)
