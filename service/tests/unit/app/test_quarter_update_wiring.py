from contextlib import closing
from datetime import UTC, datetime

from fakes import InMemoryStorage
from solidus.app.runtime import loaded_research
from solidus.kernel.facade import Company


class Research:
    """Answers one item a page, as `read_research` pages."""

    def read_research(self, *, company: str, include_text: bool, limit: int, offset: int) -> dict:
        items = [{"item": "section:business"}, {"item": "section:risks"}]
        return {"latest": None, "items": items[offset:offset + 1], "more": 1 - offset}


def test_the_research_of_a_loaded_company_is_every_page_of_it():
    storage = InMemoryStorage()
    with closing(storage.open()) as store:
        store.register_company(Company("NKE", "0000000002", "NIKE, Inc.", "0531"))
        store.register_company(Company("LULU", "0000000003", "Lulu", "0131"))
        store.mark_loaded("NKE", datetime(2026, 12, 25, tzinfo=UTC))

    assert loaded_research(storage, Research(), "NKE") == {
        "company": "NKE", "latest": None, "items": [{"item": "section:business"}, {"item": "section:risks"}]}
    assert loaded_research(storage, Research(), "LULU") is None
    assert loaded_research(storage, Research(), "DECK") is None
