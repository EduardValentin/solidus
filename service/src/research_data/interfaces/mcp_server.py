import inspect
import logging
import sys
import threading
from collections.abc import Callable
from contextlib import redirect_stdout
from typing import Annotated, Any

from mcp.server import MCPServer
from pydantic import Field

from research_data.aggregate.mapping import COVER_STATEMENT
from research_data.domain.line_items import REGISTRY
from research_data.store.sqlite_store import TABLES, UnknownTable
from research_data.usecases import collect_company as company
from research_data.usecases import documents, mappings, prices, read, text_figures
from research_data.usecases.context import ServiceContext

logger = logging.getLogger(__name__)

SERVER_NAME = "research-data"
DEFAULT_ROWS = 200
MAXIMUM_ROWS = 1000
MAPPABLE_LINE_ITEMS = tuple(name for name, item in REGISTRY.items() if item.statement != COVER_STATEMENT)

Result = dict[str, Any]

Subject = Annotated[str, Field(description=(
    "The ticker being researched, such as NKE. Its database receives the data and is the one read."))]
Company = Annotated[str, Field(description=(
    "The company to work on: the same ticker as subject, or one of its peers, such as ADDYY."))]
FiscalYear = Annotated[int, Field(description="A fiscal year as a whole number, such as 2025.")]

_use_case_lock = threading.Lock()


def build_server(context: ServiceContext) -> MCPServer:
    server = MCPServer(SERVER_NAME)

    def register(tool: Callable[..., Result]) -> Callable[..., Result]:
        server.add_tool(tool, description=inspect.cleandoc(tool.__doc__))
        return tool

    @register
    def collect_company(subject: Subject, ticker: Company) -> Result:
        """Collects a company's reported financial statements from the SEC for its most recent fiscal years and stores them in the subject's database.
        Returns a receipt with the company, the periods found, each line item's status, the failed checks and the sources used, or a status of failed with the reason."""
        return _answer("collect_company", lambda: company.collect_company(
            context, subject=subject, ticker=ticker).to_dict())

    @register
    def collect_documents(subject: Subject, ticker: Company) -> Result:
        """Saves a company's recent annual report sections, results press releases, proxy statement and insider transactions as text files under the subject's folder.
        Returns the status, the documents written with their kind, path and period, and the documents that could not be found."""
        return _answer("collect_documents", lambda: documents.collect_documents(
            context, subject=subject, ticker=ticker).to_dict())

    @register
    def collect_price(subject: Subject, ticker: Company) -> Result:
        """Stores a company's latest closing share price and its share split history in the subject's database.
        Returns the status, the date of the closing price and its source, or a status of failed with the reason."""
        return _answer("collect_price", lambda: prices.collect_price(context, subject=subject, ticker=ticker))

    @register
    def read_statement_as_filed(
        subject: Subject,
        ticker: Company,
        statement: Annotated[str, Field(description=(
            f"Which statement to show: one of {', '.join(read.STATEMENT_TABLES)}."))],
        fiscal_year: FiscalYear,
    ) -> Result:
        """Shows one financial statement of an already collected company exactly as the annual report presents it, line by line.
        Returns the rows in order, each with its label, tag, value and the line item it feeds, or null when no line item uses it."""
        return _answer("read_statement_as_filed", lambda: {"rows": read.read_statement_as_filed(
            context, subject=subject, ticker=ticker, statement=statement, fiscal_year=fiscal_year)})

    @register
    def propose_mapping(
        subject: Subject,
        ticker: Company,
        line_item: Annotated[str, Field(description=(
            f"The line item to fill: one of {', '.join(MAPPABLE_LINE_ITEMS)}."))],
        expression: Annotated[str, Field(description=(
            "The tags that make up the line item, as shown by read_statement_as_filed: one tag such as "
            "us-gaap:GrossProfit, or tags joined by + and -. Never a number."))],
        fiscal_year_from: Annotated[int | None, Field(description=(
            "The first fiscal year the mapping covers, or null for every year up to fiscal_year_to."))] = None,
        fiscal_year_to: Annotated[int | None, Field(description=(
            "The last fiscal year the mapping covers, or null for every year from fiscal_year_from."))] = None,
    ) -> Result:
        """Tests a proposed source for a line item against the filed statements and, if every check passes, saves it and recomputes the company's figures.
        Returns whether it was accepted, the reasons it was refused, and the resulting values keyed by fiscal year."""
        def propose() -> Result:
            proposal = mappings.propose_mapping(
                context, subject=subject, ticker=ticker, line_item=line_item, expression=expression,
                fiscal_year_from=fiscal_year_from, fiscal_year_to=fiscal_year_to)
            return {"accepted": proposal.accepted, "reasons": proposal.reasons,
                    "values": {str(year): value for year, value in proposal.values.items()}}

        return _answer("propose_mapping", propose)

    @register
    def record_text_figure(
        subject: Subject,
        ticker: Company,
        name: Annotated[str, Field(description="A short name for the figure, such as revenue_guidance.")],
        period: Annotated[str, Field(description="The period the figure is for, such as FY2026 or Q4 FY2026.")],
        number_as_written: Annotated[str, Field(description=(
            "The number exactly as the document writes it, such as 12.5, 11,697 or (0.14), without the scale word."))],
        scale: Annotated[str, Field(description=(
            f"The scale the document gives the number in: one of {', '.join(text_figures.SCALES)}."))],
        unit: Annotated[str, Field(description=f"The figure's unit: one of {', '.join(text_figures.UNITS)}.")],
        document: Annotated[str, Field(description=(
            "The path of a saved document under the subject's folder, as collect_documents reports it, "
            "such as tickers/NKE/.raw/documents/NKE/press-release-2026-06-30.md."))],
        passage: Annotated[str, Field(description=(
            "The sentence or table row containing the number, copied word for word from the document."))],
        scale_passage: Annotated[str | None, Field(description=(
            "A table heading copied from the document that states the scale, such as (Dollars in millions), "
            "when the passage itself does not; otherwise null."))] = None,
    ) -> Result:
        """Records a figure quoted from a saved document, such as guidance in a press release, after checking that the passage, the number and its scale appear in the document.
        Returns whether it was stored, the reason it was refused, and the stored value with its scale applied."""
        return _answer("record_text_figure", lambda: text_figures.record_text_figure(
            context, subject=subject, ticker=ticker, name=name, period=period,
            number_as_written=number_as_written, scale=scale, unit=unit, document=document, passage=passage,
            scale_passage=scale_passage))

    @register
    def read_data(
        subject: Subject,
        table: Annotated[str, Field(description=f"The table to read: one of {', '.join(TABLES)}.")],
        ticker: Annotated[str | None, Field(description=(
            "Only rows for this company, the subject or a peer; null for every company in the database."))] = None,
        filters: Annotated[dict[str, str | int | float | None] | None, Field(description=(
            "Only rows whose columns equal these values, such as {\"fiscal_year\": 2025, \"line_item\": "
            "\"revenue\"}; a null value matches an empty column. Column names are the keys of the rows returned."))
        ] = None,
        limit: Annotated[int, Field(description=(
            f"The most rows to return, from 1 to {MAXIMUM_ROWS}; larger values return {MAXIMUM_ROWS}."))
        ] = DEFAULT_ROWS,
        offset: Annotated[int, Field(description="How many matching rows to skip before the first one returned.")] = 0,
    ) -> Result:
        """Reads stored rows from one table of the subject's database, optionally narrowed to one company and to column values.
        Returns the rows of the requested page, the total number of matching rows, and whether more rows follow the page."""
        def page() -> Result:
            rows = read.read_data(context, subject=subject, table=table, ticker=ticker, **(filters or {}))
            start = max(offset, 0)
            shown = rows[start:start + min(max(limit, 1), MAXIMUM_ROWS)]
            return {"table": table, "rows": shown, "row_count": len(rows),
                    "truncated": start + len(shown) < len(rows)}

        return _answer("read_data", page)

    return server


def _answer(tool: str, call: Callable[[], Result]) -> Result:
    try:
        with _use_case_lock, redirect_stdout(sys.stderr):
            return call()
    except UnknownTable as error:
        return {"error": f"{error} is not a table; use one of {', '.join(TABLES)}"}
    except ValueError as error:
        return {"error": str(error)}
    except Exception as error:
        logger.exception("the %s tool failed", tool)
        return {"error": f"internal error: {type(error).__name__}: {error}"}
