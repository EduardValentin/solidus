import json
from contextlib import closing
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

import pytest

from fakes import FakeSecSource, InMemoryJobQueue, InMemoryStorage, edit_recent_filings
from solidus.collection.ports.facade import SecUnavailable
from solidus.companies.ports.facade import CompanySigns, LoadRefused, NotFound
from solidus.companies.usecases.facade import (
    await_peer_loads,
    company_depth,
    CompanyPorts,
    CompanyService,
    link_peers,
    refresh_and_wait,
)
from solidus.kernel.facade import Breakdown, BreakdownMember, Company, InvalidTicker, LineItemValue, MetricValue, YearEndChange
from solidus.sources.sec.parse.facade import SecParser

NOW = datetime(2026, 12, 5, 12, 0, tzinfo=UTC)
MINI = Company("MINI", "0000000002", "Mini Corp", "1231")
PEER = Company("PEER", "0000000003", "Peer Inc", "1231")
ANNUAL_REPORTS = ("0000000000-25-000001", "0000000000-26-000001")
BANK_WARNING = "a bank's statements do not fit the standard rows"
INSURER_WARNING = "an insurer's statements do not fit the standard rows"
LIST_ENTRY_FIELDS = ["ticker", "name", "favourite", "depth", "loaded_at", "refreshed_at", "warning", "jobs",
                     "attention", "revenue"]
JOB_FIELDS = ["id", "kind", "company", "status", "progress", "error", "created_at", "started_at", "finished_at"]
EVERY_SEC_FILE = {"company_tickers.json", "submissions.json", "company_facts.json"}


class Clock:
    def __init__(self) -> None:
        self.moment = NOW

    def __call__(self) -> datetime:
        return self.moment


@dataclass
class World:
    sec: FakeSecSource
    storage: InMemoryStorage
    jobs: InMemoryJobQueue
    folder: Path
    clock: Clock

    @property
    def service(self) -> CompanyService:
        return self.service_with()

    def service_with(self, *, signs: tuple = (), storage=None) -> CompanyService:
        return CompanyService(self.ports(signs=signs, storage=storage))

    def ports(self, *, signs: tuple = (), storage=None) -> CompanyPorts:
        return CompanyPorts(self.sec, SecParser(), storage or self.storage, self.jobs, signs, self.clock)

    def load(self, company: Company) -> None:
        self.store_loaded(company)
        job = self.jobs.claim(("load_company",))
        self.jobs.finish(job.id, "done")

    def known(self, ticker: str):
        with closing(self.storage.open_read_only()) as reader:
            return reader.known_company(ticker)

    def peers(self, ticker: str) -> list[str]:
        with closing(self.storage.open_read_only()) as reader:
            return reader.peers(ticker)

    def every_job(self) -> list:
        return [job for job_id in range(1, 100) if (job := self.jobs.get(job_id)) is not None]

    def store_known(self, company: Company) -> None:
        with closing(self.storage.open()) as store:
            store.register_company(company)

    def store_loaded(self, company: Company, days_old: float = 0) -> None:
        with closing(self.storage.open()) as store:
            store.upsert_company(company, NOW)
            store.mark_loaded(company.ticker, NOW - timedelta(days=days_old))

    def write_tickers(self, entries: list[tuple[str, str]]) -> None:
        payload = {str(index): {"cik_str": index + 2, "ticker": ticker, "title": title}
                   for index, (ticker, title) in enumerate(entries)}
        (self.folder / "company_tickers.json").write_text(json.dumps(payload))

    def write_sic(self, sic: str | None) -> None:
        path = self.folder / "submissions.json"
        submissions = json.loads(path.read_text())
        submissions.pop("sic", None)
        if sic is not None:
            submissions["sic"] = sic
        path.write_text(json.dumps(submissions))


@pytest.fixture
def world(mini_sec) -> World:
    return World(FakeSecSource(mini_sec), InMemoryStorage(), InMemoryJobQueue(), mini_sec, Clock())


@dataclass(frozen=True)
class FixedSigns:
    reported: CompanySigns

    def signs(self, company: str) -> CompanySigns:
        return self.reported


def _value(line_item: str, fiscal_year: int, status: str) -> LineItemValue:
    return LineItemValue(line_item, "FY", fiscal_year, None, date(fiscal_year, 12, 31), None, status, None, "")


class TestSearch:
    def test_a_search_matches_ticker_and_name(self, world):
        world.write_tickers([("MINI", "Mini Corp"), ("ACME", "Acme Minimal Inc"), ("ZETA", "Zeta Holdings")])

        matches = world.service.search_companies(query=" mini ")

        assert matches == [{"ticker": "MINI", "name": "Mini Corp", "loaded": False},
                           {"ticker": "ACME", "name": "Acme Minimal Inc", "loaded": False}]

    def test_a_search_puts_the_exact_ticker_first_and_stops_at_twenty(self, world):
        starting = [(f"AB{index:02d}", f"Starting {index}") for index in range(19, -1, -1)]
        named = [(f"Z{index:02d}", f"Grab {index}") for index in range(9)]
        world.write_tickers([*starting, *named, ("AB", "Exact")])

        matches = world.service.search_companies(query="ab")

        assert [match["ticker"] for match in matches] == ["AB", *(f"AB{index:02d}" for index in range(19))]

    def test_an_empty_search_finds_nothing(self, world):
        assert world.service.search_companies(query="   ") == []

    def test_a_search_says_which_companies_are_loaded(self, world):
        world.write_tickers([("MINI", "Mini Corp"), ("MINX", "Minx Ltd"), ("MINY", "Miny Ltd")])
        world.store_loaded(MINI)
        world.store_known(Company("MINX", "0000000003", "Minx Ltd", "1231"))

        matches = world.service.search_companies(query="MIN")

        assert [(match["ticker"], match["loaded"]) for match in matches] == [
            ("MINI", True), ("MINX", False), ("MINY", False)]


class TestLoading:
    def test_a_load_request_stores_the_company_before_its_job(self, world):
        job = world.service.request_load(ticker="mini")

        assert (job["kind"], job["status"], job["company"]) == ("load_company", "queued", "MINI")
        [entry] = world.service.list_companies()
        assert (entry["ticker"], entry["depth"], entry["jobs"]) == ("MINI", None, [job])

    def test_a_second_load_request_returns_the_first_job(self, world):
        first = world.service.request_load(ticker="MINI")

        second = world.service.request_load(ticker="MINI")

        assert second["id"] == first["id"]
        assert len(world.every_job()) == 1

    def test_a_foreign_filer_is_refused_with_the_reason(self, world):
        edit_recent_filings(world.folder, drop=ANNUAL_REPORTS)

        with pytest.raises(LoadRefused, match="^MINI files no US GAAP annual report$"):
            world.service.request_load(ticker="MINI")

        assert world.known("MINI") is None
        assert world.every_job() == []

    def test_an_unlisted_ticker_is_not_found_and_stores_nothing(self, world):
        with pytest.raises(NotFound, match="^ZZZZ is not a ticker the SEC lists$"):
            world.service.request_load(ticker="zzzz")

        assert world.known("ZZZZ") is None
        assert world.every_job() == []

    def test_a_text_that_is_not_a_ticker_is_refused(self, world):
        with pytest.raises(InvalidTicker):
            world.service.request_load(ticker="not a ticker")

    def test_the_sec_being_unreachable_stores_nothing(self, world):
        world.sec.fail_on = {"submissions.json"}

        with pytest.raises(SecUnavailable):
            world.service.request_load(ticker="MINI")

        assert world.known("MINI") is None
        assert world.every_job() == []

    def test_a_load_request_for_a_known_company_does_not_call_the_sec(self, world):
        world.store_known(MINI)
        world.sec.fail_on = set(EVERY_SEC_FILE)

        job = world.service.request_load(ticker="MINI")

        assert (job["kind"], job["company"]) == ("load_company", "MINI")

    @pytest.mark.parametrize("sic, warning", [("6021", BANK_WARNING), ("6331", INSURER_WARNING)])
    def test_a_bank_or_an_insurer_loads_with_a_warning(self, world, sic, warning):
        world.write_sic(sic)

        job = world.service.request_load(ticker="MINI")

        assert job["kind"] == "load_company"
        assert world.service.open_company(ticker="MINI")["warning"] == warning
        assert world.service.list_companies()[0]["warning"] == warning

    @pytest.mark.parametrize("sic", ["3021", "6200", "bank", None])
    def test_another_industry_has_no_warning(self, world, sic):
        world.write_sic(sic)
        world.service.request_load(ticker="MINI")

        assert world.service.open_company(ticker="MINI")["warning"] is None

    def test_a_load_request_for_a_loaded_company_is_a_refresh(self, world):
        world.store_loaded(MINI)

        job = world.service.request_load(ticker="MINI")

        assert job["kind"] == "refresh_company"

    def test_a_refresh_request_for_a_company_not_yet_loaded_is_a_load(self, world):
        world.store_known(MINI)

        job = world.service.request_refresh(ticker="MINI")

        assert job["kind"] == "load_company"

    def test_a_refresh_request_returns_the_load_that_is_waiting(self, world):
        load = world.service.request_load(ticker="MINI")

        refresh = world.service.request_refresh(ticker="MINI")

        assert refresh == load

    def test_a_refresh_request_for_an_unknown_company_is_not_found(self, world):
        with pytest.raises(NotFound, match="^MINI is not loaded$"):
            world.service.request_refresh(ticker="MINI")


class TestOrder:
    def test_the_list_puts_favourites_first_then_tickers(self, world):
        for ticker in ("ZETA", "BETA", "ALFA", "YARD"):
            world.store_known(Company(ticker, f"00000000{ticker}", ticker, "1231"))
        world.service.set_favourite(ticker="ZETA", favourite=True)
        world.service.set_favourite(ticker="BETA", favourite=True)

        assert [entry["ticker"] for entry in world.service.list_companies()] == ["BETA", "ZETA", "ALFA", "YARD"]


class TestStatus:
    def test_opening_a_company_eight_days_old_queues_one_refresh(self, world):
        world.store_loaded(MINI, days_old=8)

        status = world.service.open_company(ticker="MINI")
        again = world.service.open_company(ticker="MINI")

        [job] = world.every_job()
        assert job.kind == "refresh_company"
        assert [each["id"] for each in status["jobs"]] == [job.id]
        assert [each["id"] for each in again["jobs"]] == [job.id]

    @pytest.mark.parametrize("days_old", [6, 7])
    def test_opening_it_six_or_exactly_seven_days_old_queues_none(self, world, days_old):
        world.store_loaded(MINI, days_old=days_old)

        status = world.service.open_company(ticker="MINI")

        assert status["jobs"] == []
        assert world.every_job() == []

    def test_opening_a_company_not_yet_loaded_queues_nothing(self, world):
        world.store_known(MINI)

        status = world.service.open_company(ticker="MINI")

        assert list(status) == [*LIST_ENTRY_FIELDS, "gaps", "waiting", "year_end_changes", "proposal_refusal"]
        assert (status["depth"], status["gaps"], status["loaded_at"], status["refreshed_at"]) == (
            None, None, None, None)
        assert status["waiting"] == []
        assert world.every_job() == []

    def test_opening_an_unknown_company_is_not_found(self, world):
        with pytest.raises(NotFound, match="^MINI is not loaded$"):
            world.service.open_company(ticker="MINI")

    def test_the_status_says_why_no_projection_can_be_proposed(self, world):
        world.store_loaded(MINI)

        status = world.service.open_company(ticker="MINI")

        assert status["proposal_refusal"] == "MINI is not researched; run research first"

    def test_a_loaded_company_shows_its_moments_and_depth(self, world):
        world.store_loaded(MINI, days_old=1)

        status = world.service.open_company(ticker="MINI")

        assert status["depth"] == "loaded"
        assert status["loaded_at"] == (NOW - timedelta(days=1)).isoformat()
        assert status["refreshed_at"] == (NOW - timedelta(days=1)).isoformat()

    def test_the_gaps_are_listed(self, world):
        world.store_loaded(MINI)
        with closing(world.storage.open()) as store:
            store.replace_values("MINI", [
                _value("revenue", 2024, "unmapped"), _value("revenue", 2025, "unmapped"),
                _value("cost_of_revenue", 2025, "mismatch"),
                _value("operating_income", 2024, "mismatch"), _value("operating_income", 2025, "unmapped"),
                _value("net_income", 2025, "resolved"),
            ])
            store.replace_breakdowns("MINI", "products", [
                Breakdown("products", "revenue", (BreakdownMember("Shoes", ("mini:ShoesMember",)),), None, None)])

        gaps = world.service.open_company(ticker="MINI")["gaps"]

        def entry(label, *fiscal_years):
            return {"label": label, "fiscal_years": list(fiscal_years)}

        assert gaps == {"evidence": [], "groups": [
            {"sentence": "2 line items have no source",
             "entries": [entry("Revenue", 2024, 2025), entry("Operating income", 2025)]},
            {"sentence": "2 line items differ from the filed statement",
             "entries": [entry("Cost of revenue", 2025), entry("Operating income", 2024)]},
            {"sentence": "4 revenue breakdowns are missing",
             "entries": [entry("No revenue breakdown by segment"), entry("No revenue breakdown by region"),
                         entry("No revenue breakdown by product"), entry("No revenue breakdown by sales channel")]},
        ]}

    def test_current_gaps_show_the_missing_metrics_they_affect_before_historical_gaps(self, world):
        world.store_loaded(MINI)
        with closing(world.storage.open()) as store:
            store.replace_values("MINI", [_value("revenue", 2024, "unmapped"), _value("capex", 2025, "unmapped")])
            store.replace_metrics("MINI", [MetricValue("fcf", "FY", 2025, None, None, ("capex", "cfo"), ())])

        entries = world.service.open_company(ticker="MINI")["gaps"]["groups"][0]["entries"]

        assert entries[0]["label"].endswith("needed for 1 FY2025 metric")
        assert entries[1]["label"] == "Revenue"

    def test_a_sign_source_deepens_the_status_and_says_what_waits(self, world):
        world.store_loaded(MINI)
        world.store_known(PEER)
        service = world.service_with(signs=(
            FixedSigns(CompanySigns("researched", ("the research is running",))),
            FixedSigns(CompanySigns("projected", ("a verdict waits for its assumptions",)))))

        loaded = service.open_company(ticker="MINI")
        not_loaded = service.open_company(ticker="PEER")

        assert loaded["depth"] == "projected"
        assert loaded["waiting"] == ["the research is running", "a verdict waits for its assumptions"]
        assert (not_loaded["depth"], not_loaded["waiting"]) == (None, [])
        assert loaded["proposal_refusal"] is None

    def test_the_depth_of_a_company_is_read_without_queueing_anything(self, world):
        world.store_loaded(MINI, days_old=30)
        world.store_known(PEER)
        ports = world.ports(signs=(FixedSigns(CompanySigns("researched", ())),))

        depths = [company_depth(ports, ticker) for ticker in ("mini", "PEER", "NONE", "not a ticker")]

        assert depths == ["researched", None, None, None]
        assert world.every_job() == []

    def test_the_list_holds_every_known_company_and_queues_nothing(self, world):
        world.store_loaded(MINI, days_old=30)
        world.store_known(PEER)

        entries = world.service.list_companies()

        assert [list(entry) for entry in entries] == [LIST_ENTRY_FIELDS, LIST_ENTRY_FIELDS]
        assert [(entry["ticker"], entry["depth"]) for entry in entries] == [("MINI", "loaded"), ("PEER", None)]
        assert world.every_job() == []

    def test_a_refresh_starts_no_agent_run(self, world):
        world.store_loaded(PEER, days_old=8)
        world.service.request_load(ticker="MINI")
        world.service.request_refresh(ticker="MINI")
        world.service.open_company(ticker="PEER")

        kinds = [job.kind for job in world.every_job()]
        assert kinds == ["load_company", "refresh_company"]
        assert "agent_run" not in kinds


def _revenue(fiscal_year: int, value: float | None) -> LineItemValue:
    status = "unmapped" if value is None else "resolved"
    return LineItemValue("revenue", "FY", fiscal_year, None, date(fiscal_year, 12, 31), value, status, None, "")


def _growth(fiscal_year: int, value: float) -> MetricValue:
    return MetricValue("revenue_growth_pct", "FY", fiscal_year, None, value, ())


def _store(world, values: list, metrics: tuple = ()) -> None:
    with closing(world.storage.open()) as store:
        store.replace_values("MINI", values)
        store.replace_metrics("MINI", list(metrics))


class TestAttention:
    def test_the_list_and_the_company_page_describe_the_same_gaps(self, world):
        world.store_loaded(MINI)
        _store(world, [_value("revenue", 2025, "mismatch"), _value("cost_of_revenue", 2025, "mismatch")])

        status = world.service.open_company(ticker="MINI")

        sentences = [group["sentence"] for group in status["gaps"]["groups"]]
        assert sentences == ["2 line items differ from the filed statement", "4 revenue breakdowns are missing"]
        assert status["attention"] == sentences

    def test_line_item_gaps_stale_data_and_a_company_never_loaded_need_attention(self, world):
        world.store_loaded(MINI, days_old=8)
        world.store_known(PEER)
        _store(world, [_value("revenue", 2025, "unmapped"), _value("cost_of_revenue", 2025, "mismatch")])

        mini, peer = world.service.list_companies()

        assert mini["attention"] == [
            "1 line item has no source", "1 line item differs from the filed statement",
            "4 revenue breakdowns are missing", "data is more than seven days old"]
        assert peer["attention"] == ["not loaded; ask for the load again"]

    def test_one_gap_is_worded_as_one(self, world):
        world.store_loaded(MINI)
        _store(world, [_value("revenue", 2024, "unmapped"), _value("revenue", 2025, "unmapped")])

        assert world.service.list_companies()[0]["attention"] == [
            "1 line item has no source", "4 revenue breakdowns are missing"]

    def test_a_company_with_a_waiting_load_is_not_asked_for_again(self, world):
        world.service.request_load(ticker="MINI")

        assert world.service.list_companies()[0]["attention"] == []

    def test_stale_data_still_needs_attention_while_its_refresh_waits(self, world):
        world.store_loaded(MINI, days_old=8)

        status = world.service.open_company(ticker="MINI")

        assert status["jobs"] != []
        assert status["attention"] == ["data is more than seven days old"]

    def test_a_breakdown_not_chosen_needs_no_attention(self, world):
        world.store_loaded(MINI)

        status = world.service.open_company(ticker="MINI")

        assert status["gaps"]["groups"] != []
        assert status["attention"] == []

    def test_what_a_sign_source_says_waits_needs_attention(self, world):
        world.store_loaded(MINI, days_old=8)
        service = world.service_with(signs=(
            FixedSigns(CompanySigns(None, ("the research is running",))),
            FixedSigns(CompanySigns(None, ("a verdict waits for its assumptions",)))))

        [entry] = service.list_companies()

        assert entry["attention"] == ["data is more than seven days old", "the research is running",
                                      "a verdict waits for its assumptions"]

    def test_a_loaded_company_with_nothing_open_needs_no_attention(self, world):
        world.store_loaded(MINI)

        assert world.service.list_companies()[0]["attention"] == []


class TestRevenue:
    def test_a_row_carries_the_last_five_years_of_revenue_and_the_latest_growth(self, world):
        world.store_loaded(MINI)
        _store(world, [_revenue(year, year * 1.0) for year in range(2019, 2026)],
               (_growth(2024, 9.0), _growth(2025, 0.2)))

        revenue = world.service.list_companies()[0]["revenue"]

        assert revenue == {"years": [{"fiscal_year": year, "value": year * 1.0} for year in range(2021, 2026)],
                           "growth_pct": 0.2, "compared_with": 2024, "last_known": None}
        assert world.service.open_company(ticker="MINI")["revenue"] == revenue

    def test_the_years_run_to_the_latest_one_and_name_the_last_revenue_known(self, world):
        world.store_loaded(MINI)
        _store(world, [_revenue(2022, 1.0), _revenue(2024, 3.0), _revenue(2025, None)], ())

        revenue = world.service.list_companies()[0]["revenue"]

        assert revenue == {"years": [{"fiscal_year": 2022, "value": 1.0}, {"fiscal_year": 2023, "value": None},
                                     {"fiscal_year": 2024, "value": 3.0}, {"fiscal_year": 2025, "value": None}],
                           "last_known": {"fiscal_year": 2024, "value": 3.0}, "growth_pct": None,
                           "compared_with": None}

    def test_a_change_of_year_end_is_told_and_leaves_no_empty_year(self, world):
        world.store_loaded(MINI)
        _store(world, [_revenue(2021, 1.0), _revenue(2023, 3.0), _revenue(2024, 4.0)])
        change = YearEndChange(2021, date(2021, 12, 31), 2023, date(2022, 4, 1), date(2023, 3, 31))
        with closing(world.storage.open()) as store:
            store.replace_year_end_changes("MINI", [change])

        status = world.service.open_company(ticker="MINI")

        assert [year["fiscal_year"] for year in status["revenue"]["years"]] == [2021, 2023, 2024]
        assert status["year_end_changes"] == [change.sentence]

    def test_a_company_without_revenue_has_none(self, world):
        world.store_loaded(MINI)
        _store(world, [_revenue(2025, None)])

        assert world.service.list_companies()[0]["revenue"] is None


class TestFavourites:
    def test_a_favourite_is_stored_on_a_known_company_only(self, world):
        world.store_loaded(MINI)

        marked = world.service.set_favourite(ticker="mini", favourite=True)
        twice = world.service.set_favourite(ticker="MINI", favourite=True)
        unmarked = world.service.set_favourite(ticker="MINI", favourite=False)

        assert marked == twice == {"ticker": "MINI", "favourite": True}
        assert unmarked == {"ticker": "MINI", "favourite": False}
        assert world.known("MINI").favourite is False

    def test_a_company_not_yet_loaded_can_be_a_favourite(self, world):
        world.store_known(MINI)

        world.service.set_favourite(ticker="MINI", favourite=True)

        assert world.known("MINI").favourite is True

    def test_a_favourite_of_an_unknown_company_is_not_found(self, world):
        with pytest.raises(NotFound, match="^MINI is not loaded$"):
            world.service.set_favourite(ticker="MINI", favourite=True)


class TestPeers:
    def test_adding_a_peer_not_loaded_queues_its_load(self, world):
        world.store_loaded(PEER)

        answer = world.service.add_peer(ticker="PEER", peer="mini")

        assert world.peers("PEER") == ["MINI"]
        assert list(answer) == ["ticker", "peer", "linked", "job"]
        assert (answer["ticker"], answer["peer"], answer["linked"]) == ("PEER", "MINI", True)
        assert (answer["job"]["kind"], answer["job"]["company"]) == ("load_company", "MINI")
        assert world.known("MINI") is not None

    def test_adding_a_peer_twice_leaves_one_link_and_one_job(self, world):
        world.store_loaded(PEER)

        first = world.service.add_peer(ticker="PEER", peer="MINI")
        second = world.service.add_peer(ticker="PEER", peer="MINI")

        assert second == first
        assert world.peers("PEER") == ["MINI"]
        assert len(world.every_job()) == 1

    def test_adding_a_loaded_peer_queues_nothing(self, world):
        world.store_loaded(PEER)
        world.store_loaded(MINI)

        answer = world.service.add_peer(ticker="PEER", peer="MINI")

        assert answer["job"] is None
        assert world.every_job() == []

    def test_a_refused_peer_is_not_linked(self, world):
        world.store_loaded(PEER)
        edit_recent_filings(world.folder, drop=ANNUAL_REPORTS)

        with pytest.raises(LoadRefused):
            world.service.add_peer(ticker="PEER", peer="MINI")

        assert world.peers("PEER") == []
        assert world.known("MINI") is None
        assert world.every_job() == []

    def test_a_company_is_not_its_own_peer(self, world):
        world.store_loaded(MINI)

        with pytest.raises(ValueError, match="^MINI cannot be its own peer$"):
            world.service.add_peer(ticker="MINI", peer="mini")

    def test_a_peer_of_an_unknown_company_is_not_found(self, world):
        with pytest.raises(NotFound, match="^PEER is not loaded$"):
            world.service.add_peer(ticker="PEER", peer="MINI")

    def test_a_link_runs_one_way(self, world):
        world.store_loaded(PEER)
        world.store_loaded(MINI)

        world.service.add_peer(ticker="PEER", peer="MINI")

        assert (world.peers("PEER"), world.peers("MINI")) == (["MINI"], [])

    def test_removing_a_peer_keeps_the_peer_and_its_job(self, world):
        world.store_loaded(PEER)
        added = world.service.add_peer(ticker="PEER", peer="MINI")

        answer = world.service.remove_peer(ticker="peer", peer="mini")

        assert answer == {"ticker": "PEER", "peer": "MINI", "linked": False}
        assert world.peers("PEER") == []
        assert world.known("MINI") is not None
        assert world.jobs.get(added["job"]["id"]).status == "queued"

    def test_removing_a_link_that_is_not_there_answers_the_same(self, world):
        world.store_loaded(PEER)

        answer = world.service.remove_peer(ticker="PEER", peer="MINI")

        assert answer == {"ticker": "PEER", "peer": "MINI", "linked": False}

    def test_removing_a_peer_of_an_unknown_company_is_not_found(self, world):
        with pytest.raises(NotFound, match="^PEER is not loaded$"):
            world.service.remove_peer(ticker="PEER", peer="MINI")


class TestJobs:
    def test_a_job_is_shown_with_its_fields(self, world):
        queued = world.jobs.enqueue("load_company", "MINI", {})

        answer = world.service.job(job_id=queued.id)

        assert list(answer) == JOB_FIELDS
        assert answer == {"id": queued.id, "kind": "load_company", "company": "MINI", "status": "queued",
                          "progress": None, "error": None, "created_at": queued.created_at.isoformat(),
                          "started_at": None, "finished_at": None}

    def test_an_unknown_job_is_not_found(self, world):
        with pytest.raises(NotFound, match="^no job 999$"):
            world.service.job(job_id=999)


WRITES = {"register_company", "mark_favourite", "unmark_favourite", "link_peer", "unlink_peer"}


class _RecordingStore:
    def __init__(self, store, calls: list) -> None:
        self._store = store
        self._calls = calls

    def __getattr__(self, name: str):
        attribute = getattr(self._store, name)

        def recorded(*arguments, **keywords):
            self._calls.append((name, arguments))
            return attribute(*arguments, **keywords)

        return recorded


class _RecordingStorage:
    def __init__(self, storage: InMemoryStorage) -> None:
        self._storage = storage
        self.calls: list[tuple[str, tuple]] = []

    def open(self):
        return _RecordingStore(self._storage.open(), self.calls)

    def open_read_only(self):
        return self._storage.open_read_only()


def _written_company(call: tuple[str, tuple]) -> str:
    name, arguments = call
    return arguments[0].ticker if name == "register_company" else arguments[0]


WRITING_OPERATIONS = {
    "load an unknown company": lambda service: service.request_load(ticker="MINI"),
    "mark a favourite": lambda service: service.set_favourite(ticker="PEER", favourite=True),
    "add a peer": lambda service: service.add_peer(ticker="PEER", peer="MINI"),
    "remove a peer": lambda service: service.remove_peer(ticker="PEER", peer="MINI"),
}


@pytest.mark.parametrize("operation", sorted(WRITING_OPERATIONS))
def test_every_writing_company_operation_locks_its_company_before_it_writes(world, operation):
    world.store_loaded(PEER)
    recording = _RecordingStorage(world.storage)
    service = world.service_with(storage=recording)

    WRITING_OPERATIONS[operation](service)

    calls = recording.calls
    writes = [index for index, (name, _) in enumerate(calls) if name in WRITES]
    assert writes
    for index in writes:
        assert calls[index - 2][0] == "transaction"
        assert calls[index - 1] == ("lock_company", (_written_company(calls[index]),))


class TestPeerLoads:
    def test_linking_peers_queues_the_load_of_each_new_one(self, world):
        world.store_loaded(MINI)
        world.store_known(PEER)
        world.store_loaded(Company("OLD", "0000000004", "Old Inc", "1231"))

        linked = link_peers(world.ports(), "mini", ["peer", "OLD"])

        assert linked == "peers linked: PEER, OLD"
        assert world.peers("MINI") == ["OLD", "PEER"]
        assert [(job.kind, job.company) for job in world.every_job()] == [("load_company", "PEER")]

    def test_a_refused_peer_stops_the_linking_with_its_reason(self, world):
        world.store_loaded(MINI)
        world.store_known(PEER)

        with pytest.raises(NotFound, match="^ZZZZ is not a ticker the SEC lists$"):
            link_peers(world.ports(), "MINI", ["ZZZZ", "PEER"])

        assert world.peers("MINI") == []

    def test_linking_no_peer_says_so(self, world):
        assert link_peers(world.ports(), "MINI", []) == "no peer named"

    def test_waiting_ends_when_every_peer_is_loaded(self, world):
        world.store_loaded(MINI)
        world.store_known(PEER)
        link_peers(world.ports(), "MINI", ["PEER"])
        waits = []

        def wait(seconds: float) -> None:
            waits.append(seconds)
            world.load(PEER)

        assert await_peer_loads(world.ports(), "MINI", wait) == "peers loaded: PEER"
        assert waits == [5]

    def test_waiting_with_no_peer_linked_ends_at_once(self, world):
        world.store_loaded(MINI)

        assert await_peer_loads(world.ports(), "MINI", pytest.fail) == "no peer is linked"

    def test_a_peer_with_no_load_waiting_and_none_done_is_an_error(self, world):
        world.store_loaded(MINI)
        world.store_known(PEER)
        link_peers(world.ports(), "MINI", ["PEER"])
        world.jobs.finish(world.jobs.claim(("load_company",)).id, "failed", "the SEC did not answer")

        with pytest.raises(RuntimeError) as refused:
            await_peer_loads(world.ports(), "MINI", pytest.fail)

        assert str(refused.value) == (
            "PEER could not be loaded; ask for its load again with request_load, then continue the run")

    def test_waiting_gives_up_after_thirty_minutes(self, world):
        world.store_loaded(MINI)
        world.store_known(PEER)
        link_peers(world.ports(), "MINI", ["PEER"])
        waits = []

        with pytest.raises(RuntimeError) as given_up:
            await_peer_loads(world.ports(), "MINI", waits.append)

        assert str(given_up.value) == (
            "PEER is still loading after 30 minutes; continue the run when its load has ended")
        assert waits == [5] * 360


class TestRefreshAndWait:
    def test_waiting_ends_when_the_refresh_is_done(self, world):
        world.store_loaded(MINI)
        _store(world, [_revenue(2024, 900.0), _revenue(2025, 1000.0)])
        waits = []

        def wait(seconds: float) -> None:
            waits.append(seconds)
            world.jobs.finish(world.jobs.claim(("refresh_company",)).id, "done")

        assert refresh_and_wait(world.ports(), "mini", wait) == "collected through 2025-12-31"
        assert waits == [5]
        assert [job.kind for job in world.every_job()] == ["refresh_company"]

    def test_a_failed_refresh_is_an_error_with_its_reason(self, world):
        world.store_loaded(MINI)

        def wait(seconds: float) -> None:
            world.jobs.finish(world.jobs.claim(("refresh_company",)).id, "failed", "the SEC did not answer")

        with pytest.raises(RuntimeError) as refused:
            refresh_and_wait(world.ports(), "MINI", wait)

        assert str(refused.value) == (
            "the refresh of MINI failed: the SEC did not answer; continue the run when a refresh works")

    def test_waiting_for_a_refresh_gives_up_after_thirty_minutes(self, world):
        world.store_loaded(MINI)
        waits = []

        with pytest.raises(RuntimeError) as given_up:
            refresh_and_wait(world.ports(), "MINI", waits.append)

        assert str(given_up.value) == (
            "the refresh of MINI is still working after 30 minutes; continue the run when it has ended")
        assert waits == [5] * 360


def test_a_source_outside_the_statement_is_distinct_from_a_conflicting_amount(world):
    world.store_loaded(MINI)
    with closing(world.storage.open()) as store:
        store.replace_values("MINI", [
            LineItemValue("current_debt", "FY", 2025, None, date(2025, 12, 31), None, "mismatch",
                          "us-gaap:DebtCurrent", "us-gaap:DebtCurrent is tagged outside the balance statement"),
            _value("revenue", 2025, "mismatch"),
        ])

    groups = world.service.open_company(ticker="MINI")["gaps"]["groups"]

    assert [g["sentence"] for g in groups[:2]] == [
        "1 line item has a source outside its statement", "1 line item differs from the filed statement"]
