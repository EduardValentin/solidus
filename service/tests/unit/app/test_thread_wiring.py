from solidus.app.runtime import reply_header, started_runs

ENTRY = {"ticker": "NKE", "name": "NIKE, Inc.", "depth": "researched", "loaded_at": "2026-12-01T10:00:00+00:00",
         "refreshed_at": "2026-12-20T10:00:00+00:00"}


class Companies:
    def __init__(self, *entries: dict) -> None:
        self.entries = list(entries)

    def list_companies(self) -> list[dict]:
        return self.entries


class Research:
    """Answers two items a page, as `read_research` pages."""

    def __init__(self, *items: dict) -> None:
        self.items = list(items)
        self.asked: list[bool] = []

    def read_research(self, *, company: str, include_text: bool, limit: int, offset: int) -> dict:
        self.asked.append(include_text)
        return {"items": self.items[offset:offset + 2], "more": max(len(self.items) - offset - 2, 0)}


def item(name: str, state: str = "passed") -> dict:
    return {"item": name, "state": state, "needs_renewal": False}


def test_the_header_reads_every_page_of_the_research_without_its_text():
    research = Research(item("section:business"), item("section:risks", "missing"), item("section:strategy"))

    header = reply_header(Companies(ENTRY), research, "NKE")

    assert header == ("Company: NKE (NIKE, Inc.). Depth: researched. Data collected: 2026-12-20.\n"
                      "Research items:\nsection:business passed\nsection:strategy passed")
    assert research.asked == [False, False]


def test_a_company_that_is_not_loaded_has_no_header():
    research = Research()

    assert reply_header(Companies(), research, "NKE") is None
    assert reply_header(Companies({**ENTRY, "loaded_at": None, "depth": None}), research, "NKE") is None
    assert research.asked == []


def test_a_started_run_is_named_by_its_id_kind_and_status():
    class Run:
        id, kind = 8, "research"

    class Store:
        def started_by(self, run_id: int) -> list:
            return [Run()] if run_id == 7 else []

    class Runs:
        def run(self, *, run_id: int) -> dict:
            return {"status_label": "waiting"}

    assert started_runs(Store(), Runs(), 7) == [{"run_id": 8, "kind": "research", "status_label": "waiting"}]
