from contextlib import closing
from datetime import UTC, date, datetime

from fakes import InMemoryResearchStore, InMemoryStorage
from fakes.verdict_inputs import FakeVerdictInputs
from solidus.app.runtime import ResearchProseCheck
from solidus.figure_addresses.usecases.facade import store_figure_sources
from solidus.kernel.facade import Company, LineItemValue
from solidus.research_items.usecases.facade import ResearchPorts

NOW = datetime(2026, 12, 20, tzinfo=UTC)


def test_each_text_gets_its_own_findings_and_none_for_its_length():
    storage = InMemoryStorage()
    with closing(storage.open()) as store, store.transaction():
        store.upsert_company(Company("MINI", "0000000002", "Mini Corp", "1231"), NOW)
        store.replace_values("MINI", [
            LineItemValue("revenue", "FY", 2025, None, date(2025, 12, 31), 900_000_000.0, "resolved", None, "")])
    check = ResearchProseCheck(ResearchPorts(
        InMemoryResearchStore(), storage, store_figure_sources, lambda: NOW, lambda company: (), FakeVerdictInputs()))

    stored, invented, table = check.findings("MINI", [
        " ".join(["Revenue was $900 million."] * 200), "Revenue was $901 million.", "| a |"])

    assert stored == []
    assert invented == [
        "$901 million is not a stored figure of MINI; correct it from a table or a figure address, "
        "or record it from its document with record_text_figure"]
    assert table == ["a section holds no table; a table is shown by a panel"]
