from contextlib import closing
from dataclasses import replace
from datetime import UTC, datetime

import pytest

from fakes import FakePriceSource, FakeSecSource, FakeWebSource, InMemoryStorage, InMemoryWorkspaceFiles
from support.mini_company import add_annual_report_for_2026, mini_sec_folder
from solidus.app.diagnostics import LoggingDiagnostics
from solidus.kernel.records import Company
from solidus.reports.tables.facade import TableRenderer
from solidus.sources.sec.parse.facade import SecParser
from solidus.collection.usecases.collect_company import collect_company
from solidus.collection.usecases.context import ServiceContext
from solidus.collection.usecases.mappings import propose_mapping
from solidus.collection.usecases.report_tables import read_table, report_data

pytestmark = pytest.mark.postgres
COLLECTED_AT = datetime(2026, 11, 19, 12, 0, tzinfo=UTC)


@pytest.fixture
def both(storage, tmp_path):
    memory = InMemoryStorage()
    in_memory = ServiceContext(FakeSecSource(mini_sec_folder(tmp_path)), FakePriceSource(), FakeWebSource(),
                               InMemoryWorkspaceFiles(), memory, memory, 10, lambda: COLLECTED_AT,
                               SecParser(), TableRenderer(), LoggingDiagnostics())
    on_postgres = replace(in_memory, storage=storage, raw_tables=storage)
    for context in (in_memory, on_postgres):
        assert collect_company(context, ticker="MINI").status == "complete_with_gaps"
    return in_memory, on_postgres


def link_a_peer_with_the_figures_of_mini(context):
    with closing(context.store()) as store, store.transaction():
        store.upsert_company(Company("PEER", "0000000003", "Peer Corp", "--12-31"), COLLECTED_AT)
        store.replace_values("PEER", store.line_item_values("MINI"))
        store.replace_metrics("PEER", store.metrics("MINI"))
        store.link_peer("MINI", "PEER")


def test_a_whole_collection_reads_back_alike_from_the_fake_and_from_postgres(both):
    in_memory, on_postgres = both
    with closing(in_memory.read_store()) as fake, closing(on_postgres.read_store()) as real:
        assert fake.companies() == real.companies()
        assert fake.line_item_values("MINI") == real.line_item_values("MINI") != []
        assert fake.metrics("MINI") == real.metrics("MINI") != []
        assert fake.filings("MINI") == real.filings("MINI") != []
        assert fake.labels("MINI") == real.labels("MINI") != {}
    for table in ("income_statement", "quarters", "metrics", "segments", "filed_statement", "checks", "facts"):
        assert in_memory.raw_tables.rows(table, "MINI", {}) == on_postgres.raw_tables.rows(table, "MINI", {}) != [], table


def test_a_linked_peer_stands_beside_the_company_in_a_peer_table(both):
    in_memory, on_postgres = both
    for context in both:
        link_a_peer_with_the_figures_of_mini(context)
    with closing(on_postgres.read_store()) as real:
        assert real.peers("MINI") == ["PEER"] and real.peers("PEER") == []
        assert [peer.ticker for peer in report_data(real, "MINI").peers] == ["PEER"]
        assert report_data(real, "PEER").peers == []
    built = read_table(on_postgres, company="MINI", table="peer_growth")["markdown"]
    assert "MINI, year ended" in built and "PEER, year ended" in built
    assert built == read_table(in_memory, company="MINI", table="peer_growth")["markdown"]
    assert on_postgres.raw_tables.rows("peer_links", None, {}) == [{"ticker": "MINI", "peer": "PEER"}]


def test_private_source_rules_survive_refresh_and_stay_scoped_to_the_company(both):
    _, context = both
    item = "short_term_investments"
    proposal = propose_mapping(context, ticker="MINI", line_item=item, expression="mini:TreasuryBillsCurrent",
                               fiscal_year_from=2025, fiscal_year_to=2025)
    assert proposal.accepted
    add_annual_report_for_2026(context.sec.fixtures)

    for _ in range(2):
        assert collect_company(context, ticker="MINI").reason is None

    with closing(context.read_store()) as reader:
        assert [(m.fiscal_year_to, m.origin) for m in reader.mappings("MINI")] == [
            (2025, "agent"), (2026, "company_rule")]
        assert [v.value for v in reader.line_item_values("MINI", 2026)
                if v.line_item == item and v.period_type == "FY"] == [200]
        assert not reader.mappings("PEER")
        assert not reader.mapping_examples("PEER")
