import pytest

from fakes.journal import journaled
from solidus.collection.usecases.breakdowns import propose_breakdown
from solidus.collection.usecases.collect_company import collect_company
from solidus.collection.usecases.declarations import declare_not_reported
from solidus.collection.usecases.documents import collect_documents
from solidus.kernel.facade import ASSUMPTION_NAMES
from solidus.collection.usecases.no_breakdown import declare_no_breakdown
from solidus.collection.usecases.mappings import propose_mapping
from solidus.collection.ports.company_store import Store
from solidus.collection.ports.sources import WebPage
from solidus.collection.usecases.prices import collect_price
from solidus.collection.usecases.projections import compute_projections
from solidus.collection.usecases.text_figures import record_text_figure
from solidus.collection.usecases.web_documents import save_web_document

BUSY = "another operation is writing to this database; try again shortly"
DOCUMENT = "MINI/press-release-2025-12-31.md"
PASSAGE = "Revenue for the year was $1,000 million, up from the year before."
WEB_ADDRESS = "https://investor.mini.example.com/q4-2025-call"
CALL = "<p>" + "Operator: welcome to the fourth quarter call of the year. " * 10 + "</p>"
NORTH_SOUTH = [{"name": "North", "tags": ["mini:NorthMember"]}, {"name": "South", "tags": ["mini:SouthMember"]}]
WRITES = {name for name in vars(Store) if not name.startswith("_")} - {"lock_company"}


def record_a_figure(context):
    context.files.save(DOCUMENT, PASSAGE)
    return record_text_figure(context, ticker="MINI", name="revenue", period="FY2025", number_as_written="1,000",
                              scale="millions", unit="USD", document=DOCUMENT, passage=PASSAGE)


def save_a_page(context):
    context.web.pages[WEB_ADDRESS] = WebPage(WEB_ADDRESS, "text/html", CALL.encode())
    return save_web_document(context, ticker="MINI", url=WEB_ADDRESS, name="q4-2025-call")


CASES = {
    "collect_company": ("context_mini", lambda context: collect_company(context, ticker="MINI")),
    "collect_documents": ("context_mini", lambda context: collect_documents(context, ticker="MINI")),
    "collect_price": ("context_mini", lambda context: collect_price(context, ticker="MINI")),
    "propose_mapping": ("collected_mini", lambda context: propose_mapping(
        context, ticker="MINI", line_item="short_term_investments", expression="mini:TreasuryBillsCurrent")),
    "declare_not_reported": ("collected_mini", lambda context: declare_not_reported(
        context, ticker="MINI", line_item="research_development", fiscal_year_from=2025)),
    "propose_breakdown": ("collected_mini", lambda context: propose_breakdown(
        context, ticker="MINI", name="segments", members=NORTH_SOUTH, fiscal_year_from=2025)),
    "declare_no_breakdown": ("collected_mini", lambda context: declare_no_breakdown(
        context, ticker="MINI", name="channels")),
    "record_text_figure": ("collected_mini", record_a_figure),
    "save_web_document": ("collected_mini", save_a_page),
    "compute_projections": ("projectable_mini", lambda context: compute_projections(
        context, company="MINI", case="base", stage="proposed", assumptions={name: 5 for name in ASSUMPTION_NAMES})),
}


@pytest.mark.parametrize("use_case", sorted(CASES))
def test_every_writing_use_case_locks_its_company_before_it_writes(request, use_case):
    fixture, call = CASES[use_case]
    context, journal = journaled(request.getfixturevalue(fixture))
    call(context)
    names = [name for name, _ in journal]
    lock = names.index("lock_company")
    assert journal[lock] == ("lock_company", ("MINI",))
    assert names[lock - 1] == "transaction"
    assert lock < next(index for index, name in enumerate(names) if name in WRITES)
    assert [name for name in names[lock:] if name.startswith("fetch:")] == []


@pytest.mark.parametrize("use_case", sorted(CASES))
def test_a_company_that_stays_locked_is_refused_plainly_and_nothing_is_written(request, use_case):
    fixture, call = CASES[use_case]
    held = request.getfixturevalue(fixture)
    held.storage.busy = True
    context, journal = journaled(held)
    answer = call(context)
    assert BUSY in str(answer if isinstance(answer, dict) else answer.to_dict())
    assert [name for name, _ in journal if name in WRITES] == []
