import shutil
from contextlib import closing
from dataclasses import replace
from datetime import UTC, date, datetime
from pathlib import Path

import pytest

from disk_context import DiskContext, disk_context
from fakes import FakePriceSource, FakeSecSource, FakeWebSource, InMemoryStorage, InMemoryWorkspaceFiles
from research_data.aggregate.annual import AnnualFacts
from research_data.aggregate.annual_values import AnnualValues
from research_data.aggregate.filed_statements import FiledStatements, build_filed_statements
from research_data.domain.records import Fact, FiledRow, InstanceFact, LineItemValue, Period
from research_data.parse.filing_index import parse_summary
from research_data.parse.xbrl_instance import parse_instance
from research_data.parse.xbrl_linkbases import parse_calculation, parse_label_roles, parse_labels, parse_presentation
from research_data.usecases.collect_company import collect_company
from research_data.usecases.context import ServiceContext
from research_data.usecases.prices import collect_price

MINI = Path(__file__).parent.parent / "fixtures" / "xbrl" / "mini"


def _mini_bytes(name: str) -> bytes:
    return (MINI / name).read_bytes()


@pytest.fixture
def mini_instance() -> bytes:
    return _mini_bytes("mini-20251231_htm.xml")


@pytest.fixture
def mini_pre() -> bytes:
    return _mini_bytes("mini-20251231_pre.xml")


@pytest.fixture
def mini_cal() -> bytes:
    return _mini_bytes("mini-20251231_cal.xml")


@pytest.fixture
def mini_summary() -> bytes:
    return _mini_bytes("FilingSummary.xml")


@pytest.fixture
def mini_lab() -> bytes:
    return _mini_bytes("mini-20251231_lab.xml")


@pytest.fixture
def mini_labels(mini_lab) -> dict[str, str]:
    return parse_labels(mini_lab)


@pytest.fixture
def mini_facts(mini_instance) -> list[InstanceFact]:
    return parse_instance(mini_instance)


@pytest.fixture
def mini_inputs(mini_summary, mini_pre, mini_cal, mini_lab, mini_labels, mini_facts) -> dict:
    return {
        "statements": parse_summary(mini_summary),
        "presentation": parse_presentation(mini_pre, mini_labels, parse_label_roles(mini_lab)),
        "calculation": parse_calculation(mini_cal),
        "facts": mini_facts,
    }


@pytest.fixture
def mini(mini_inputs) -> FiledStatements:
    return build_filed_statements(**mini_inputs)


MINI_ACCESSION = "0000000000-26-000001"
MINI_FILED = date(2026, 2, 15)


def _annual_report_fact(fact: InstanceFact) -> Fact:
    return Fact(fact.concept, fact.unit, fact.period, fact.value, MINI_ACCESSION, "10-K", MINI_FILED)


@pytest.fixture
def mini_annual_facts(mini_facts) -> list[Fact]:
    return [_annual_report_fact(fact) for fact in mini_facts if not fact.dimensions]


@pytest.fixture
def mini_annual(mini_annual_facts) -> AnnualFacts:
    return AnnualFacts(mini_annual_facts, years=10)


@pytest.fixture
def mini_filed(mini) -> dict[int, FiledStatements]:
    return {2025: mini}


@pytest.fixture
def mini_resolved(mini_annual, mini_filed) -> list[LineItemValue]:
    from research_data.aggregate.mapping import resolve

    return resolve(annual_values=AnnualValues(mini_annual, mini_filed), stored=[])


@pytest.fixture
def annual_with_note_only_debt(mini_annual_facts) -> AnnualFacts:
    facts = [
        replace(fact, form="10-Q") if fact.concept == "us-gaap:LongTermDebtNoncurrent" else fact
        for fact in mini_annual_facts
    ]
    note_debt = Fact("us-gaap:LongTermDebt", "USD", Period(None, date(2025, 12, 31)), 320.0,
                     MINI_ACCESSION, "10-K", MINI_FILED)
    return AnnualFacts([*facts, note_debt], years=10)


@pytest.fixture
def annual_without_treasury_bills(mini_annual_facts) -> AnnualFacts:
    return AnnualFacts([fact for fact in mini_annual_facts if fact.concept != "mini:TreasuryBillsCurrent"], years=10)


FISCAL_2025 = Period(date(2025, 1, 1), date(2025, 12, 31))


@pytest.fixture
def mini_annual_with_custom_operating_income(mini_annual_facts) -> AnnualFacts:
    custom = Fact("mini:IncomeFromOperations", "USD", FISCAL_2025, 150.0, MINI_ACCESSION, "10-K", MINI_FILED)
    return AnnualFacts([*mini_annual_facts, custom], years=10)


@pytest.fixture
def filed_with_label(mini) -> dict[int, FiledStatements]:
    row = FiledRow("income", 99, 1, "mini:IncomeFromOperations", "Income from operations", False, FISCAL_2025, 150.0)
    return {2025: replace(mini, rows={**mini.rows, "income": [*mini.rows["income"], row]})}


def _mini_resolve(annual: AnnualFacts, filed: dict[int, FiledStatements], *mappings: tuple[str, str]):
    from research_data.aggregate.mapping import resolve
    from research_data.domain.records import LineItemMapping

    stored = [LineItemMapping(line_item, expression, None, None, "agent") for line_item, expression in mappings]
    return resolve(annual_values=AnnualValues(annual, filed), stored=stored)


@pytest.fixture
def mini_values(mini_resolved) -> list[LineItemValue]:
    return mini_resolved


@pytest.fixture
def mini_values_fully_mapped(mini_annual, mini_filed) -> list[LineItemValue]:
    return _mini_resolve(mini_annual, mini_filed, ("short_term_investments", "mini:TreasuryBillsCurrent"))


@pytest.fixture
def mini_values_with_operating_income(mini_annual, mini_filed) -> list[LineItemValue]:
    return _mini_resolve(
        mini_annual, mini_filed,
        ("operating_income", "us-gaap:GrossProfit - us-gaap:SellingGeneralAndAdministrativeExpense"),
        ("nonoperating_income", "us-gaap:InterestIncomeExpenseNonoperatingNet"),
    )


@pytest.fixture
def mini_filed_without_calculation(mini_inputs) -> dict[int, FiledStatements]:
    return {2025: build_filed_statements(**{**mini_inputs, "calculation": []})}


SEC_FIXTURES = Path(__file__).parent.parent / "fixtures" / "sec"


@pytest.fixture
def form4_xml() -> bytes:
    return (SEC_FIXTURES / "mini" / "0000000000-26-000013" / "wk-form4_1.xml").read_bytes()


FIXTURES = Path(__file__).parent.parent / "fixtures"
COLLECTED_AT = datetime(2026, 11, 19, 12, 0, tzinfo=UTC)


class _NoRawTables:
    def check_table(self, table: str) -> None:
        raise AssertionError("the in-memory context has no raw tables; read_data needs the sqlite context")

    def rows(self, subject, table, ticker, filters) -> list[dict]:
        raise AssertionError("the in-memory context has no raw tables; read_data needs the sqlite context")


def _context(sec_fixtures: Path, years: int) -> ServiceContext:
    return ServiceContext(FakeSecSource(sec_fixtures), FakePriceSource(), FakeWebSource(), InMemoryWorkspaceFiles(),
                          InMemoryStorage(), _NoRawTables(), years, lambda: COLLECTED_AT)


def _sqlite_context(tmp_path: Path, sec_fixtures: Path, years: int) -> DiskContext:
    return disk_context(tmp_path / "workspace", _context(sec_fixtures, years))


@pytest.fixture
def mini_sec(tmp_path) -> Path:
    folder = tmp_path / "sec"
    shutil.copytree(FIXTURES / "sec" / "mini", folder)
    shutil.copytree(FIXTURES / "xbrl" / "mini", folder / MINI_ACCESSION, dirs_exist_ok=True)
    return folder


@pytest.fixture
def context_mini(mini_sec) -> ServiceContext:
    return _context(mini_sec, years=10)


@pytest.fixture
def context_nike() -> ServiceContext:
    return _context(FIXTURES / "sec" / "nke-fy2026", years=1)


@pytest.fixture
def collected_mini(context_mini) -> ServiceContext:
    collect_company(context_mini, subject="MINI", ticker="MINI")
    return context_mini


@pytest.fixture
def priced_mini(collected_mini) -> ServiceContext:
    collect_price(collected_mini, subject="MINI", ticker="MINI")
    return collected_mini


@pytest.fixture
def projectable_mini(priced_mini) -> ServiceContext:
    """MINI reports no share count, so give its latest year 40 million diluted shares and the earnings per share."""
    with closing(priced_mini.store("MINI")) as store:
        values = store.line_item_values("MINI")
        latest = max(row.fiscal_year for row in values if row.period_type == "FY")
        store.replace_values("MINI", [
            replace(row, value=40.0, status="resolved")
            if (row.line_item, row.period_type, row.fiscal_year) == ("diluted_shares", "FY", latest) else row
            for row in values])
        store.replace_metrics("MINI", [
            replace(row, value=3.0)
            if (row.metric, row.period_type, row.fiscal_year) == ("eps", "FY", latest) else row
            for row in store.metrics("MINI")])
    return priced_mini


@pytest.fixture
def sqlite_context_mini(tmp_path, mini_sec) -> DiskContext:
    return _sqlite_context(tmp_path, mini_sec, years=10)


@pytest.fixture
def sqlite_context_nike(tmp_path) -> DiskContext:
    return _sqlite_context(tmp_path, FIXTURES / "sec" / "nke-fy2026", years=1)


@pytest.fixture
def sqlite_collected_mini(sqlite_context_mini) -> DiskContext:
    collect_company(sqlite_context_mini, subject="MINI", ticker="MINI")
    return sqlite_context_mini


@pytest.fixture
def short_lock_timeout(monkeypatch):
    monkeypatch.setattr("research_data.store.sqlite_store.LOCK_TIMEOUT_SECONDS", 0.01)
