from contextlib import closing
from datetime import date, datetime, UTC

import pytest

from fakes import InMemoryStorage, InMemoryWorkspaceFiles
from solidus.companies.ports.facade import NotFound
from solidus.kernel.facade import Company
from solidus.research_items.ports.facade import DocumentRefused
from solidus.research_items.usecases.facade import SavedDocumentService

SAVED_AT = datetime(2026, 12, 6, 12, 0, tzinfo=UTC)
CALL = "NKE/web/call.md"
ANNUAL = "NKE/10-K/risks.md"
RELEASE = "NKE/press_release/q4.md"
TEXTS = {
    ANNUAL: b"Intro\nWe face intense  competition.\nEnd",
    RELEASE: b"Competition \xff rose\r\nRevenue fell",
    CALL: b"No rival was named",
}


@pytest.fixture
def storage():
    storage = InMemoryStorage()
    with closing(storage.open()) as store, store.transaction():
        for ticker in ("NKE", "LULU", "BARE"):
            store.upsert_company(Company(ticker, "0000000002", f"{ticker} Corp", "1231"), SAVED_AT)
        store.add_document("NKE", "web", "", None, CALL, url="https://investor.example.com/call", saved_at=SAVED_AT)
        store.add_document("NKE", "10-K", "acc-1", date(2026, 5, 31), ANNUAL)
        store.add_document("NKE", "press_release", "acc-2", date(2025, 5, 31), RELEASE)
        store.add_document("LULU", "10-K", "acc-3", date(2026, 5, 31), "LULU/10-K/risks.md")
    return storage


@pytest.fixture
def files():
    files = InMemoryWorkspaceFiles()
    files.files.update({**TEXTS, "LULU/10-K/risks.md": b"competition at LULU", "NKE/stray.md": b"competition"})
    return files


@pytest.fixture
def service(storage, files):
    return SavedDocumentService(storage, files)


def add_row(storage, path, kind="10-K"):
    with closing(storage.open()) as store, store.transaction():
        store.add_document("NKE", kind, path, date(2024, 5, 31), path)


def listed(service, kind=None, limit=50, offset=0):
    return service.list_documents(company="nke", kind=kind, limit=limit, offset=offset)


def searched(service, query="competition", kind=None, path=None, limit=20, offset=0):
    return service.search_documents(company="NKE", query=query, kind=kind, path=path, limit=limit, offset=offset)


def reasons_of(call):
    with pytest.raises(DocumentRefused) as refused:
        call()
    return list(refused.value.reasons)


def not_saved(path):
    return f"path {path} is not a saved document of NKE; list them with list_documents"


def gone(path):
    return f"{path} is listed but its file is missing; collect the documents again with collect_documents"


def test_documents_are_listed_with_their_line_counts(service):
    assert listed(service) == {"documents": [
        {"path": ANNUAL, "kind": "10-K", "period_end": "2026-05-31", "url": None, "saved_at": None, "lines": 3},
        {"path": RELEASE, "kind": "press_release", "period_end": "2025-05-31", "url": None, "saved_at": None,
         "lines": 2},
        {"path": CALL, "kind": "web", "period_end": None, "url": "https://investor.example.com/call",
         "saved_at": "2026-12-06T12:00:00+00:00", "lines": 1},
    ], "more": 0}


def test_a_list_is_bounded_and_says_how_many_more(service):
    first = listed(service, limit=0, offset=-4)
    assert ([each["path"] for each in first["documents"]], first["more"]) == ([ANNUAL], 2)
    assert [each["path"] for each in listed(service, limit=1, offset=2)["documents"]] == [CALL]
    assert [each["path"] for each in listed(service, kind="web")["documents"]] == [CALL]


def test_a_listed_file_that_is_gone_has_no_line_count(service, files):
    del files.files[CALL]
    assert [each["lines"] for each in listed(service)["documents"]] == [3, 2, None]


def test_rows_outside_the_companys_folder_are_not_documents(service, storage):
    add_row(storage, "LULU/10-K/risks.md")
    add_row(storage, "NKE/../LULU/10-K/risks.md")
    assert [each["path"] for each in listed(service)["documents"]] == [ANNUAL, RELEASE, CALL]


def test_a_company_that_is_not_loaded_is_not_found(service):
    with pytest.raises(NotFound, match="^ADS is not loaded; load it with request_load first$"):
        service.list_documents(company="ads", kind=None, limit=50, offset=0)


def test_a_search_returns_passages_with_their_lines(service):
    assert searched(service, query="  COMPETITION ") == {"passages": [
        {"path": ANNUAL, "line": 2, "text": "We face intense  competition.", "before": "Intro", "after": "End"},
        {"path": RELEASE, "line": 1, "text": "Competition \ufffd rose", "before": "", "after": "Revenue fell"},
    ], "more": 0}


def test_a_search_can_be_limited_to_a_kind_or_one_path(service):
    assert [each["path"] for each in searched(service, kind="press_release")["passages"]] == [RELEASE]
    assert [each["path"] for each in searched(service, path=ANNUAL)["passages"]] == [ANNUAL]


def test_a_search_is_bounded_and_says_how_many_more(service, files):
    files.files[ANNUAL] = b"competition\n" * 80
    first = searched(service, limit=500)
    assert (len(first["passages"]), first["more"]) == (50, 31)
    last = searched(service, limit=0, offset=80)
    assert ([each["path"] for each in last["passages"]], last["more"]) == ([RELEASE], 0)


@pytest.mark.parametrize(("matches", "more"), [(1_000, 999), (1_001, "at least 1000"), (5_000, "at least 1000")])
def test_a_search_stops_counting_at_1000_more(service, files, matches, more):
    files.files[ANNUAL] = b"competition\n" * matches
    assert searched(service, path=ANNUAL, limit=1)["more"] == more


def test_a_search_skips_a_file_that_is_gone_but_refuses_one_asked_for(service, files):
    del files.files[ANNUAL]
    assert [each["path"] for each in searched(service)["passages"]] == [RELEASE]
    assert reasons_of(lambda: searched(service, path=ANNUAL)) == [gone(ANNUAL)]


def test_an_unknown_kind_is_refused_with_the_kinds_the_company_has(service):
    reason = "kind 10-Q is not a kind of NKE's documents; use one of 10-K, press_release, web"
    assert reasons_of(lambda: listed(service, kind="10-Q")) == [reason]
    assert reasons_of(lambda: searched(service, kind="10-Q")) == [reason]


def test_a_kind_of_a_company_without_documents_is_refused(service):
    assert reasons_of(lambda: service.list_documents(company="BARE", kind="10-K", limit=50, offset=0)) == [
        "BARE has no saved documents; collect them with collect_documents"]


def test_a_short_query_is_refused(service):
    assert reasons_of(lambda: searched(service, query="  ab  ", path="x")) == [
        "query must be at least three characters", not_saved("x")]
