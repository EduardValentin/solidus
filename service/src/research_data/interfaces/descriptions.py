from research_data.usecases import declarations, mappings, read, text_figures

INSTRUCTIONS = (
    "Collects US-listed companies' SEC filings, prices and documents into one database per researched ticker. "
    "The collecting tools return a receipt, never the data; read the data back with read_data. "
    "Calls run one at a time within one running service."
)

TABLE_CONTENTS = (
    "companies: the subject and its peers",
    "income_statement, balance_sheet, cash_flow: annual line items of that statement",
    "quarters: quarterly and trailing-twelve-month line items",
    "metrics: ratios and growth figures computed from the line items; inputs_not_reported names the inputs counted as zero because "
    "the company does not report that line (only long_term_debt, current_debt and short_term_investments ever are)",
    "segments: revenue and other figures broken down by segment, geography or product",
    "filed_statement: statements as the company presented them",
    "mappings: saved sources for line items",
    "declarations: line items declared not reported with declare_not_reported, with the fiscal years each covers",
    "breakdowns: saved breakdowns of revenue by segment, region, product or channel, with their members and the "
    "fiscal years each covers",
    "breakdown_figures: each breakdown member's amount, share of the total and growth against the prior year, "
    "by fiscal year",
    "checks: results of the checks against the filed statements",
    "insider_transactions: insider buys and sells",
    "documents: the documents saved (annual report sections and notes to the financial statements, press releases, "
    "executive-change filings, proxy statement), with the address and the time saved for a web page",
    "text_figures: figures recorded from documents, each with a fingerprint of its passage; a figure from a web "
    "document has no passage, only the page's address and the time it was saved",
    "price: the latest closing price",
    "filings: the filings collected",
    "facts: the raw tagged figures with the filing each came from",
    "splits: share splits",
)

COLLECT_COMPANY = (
    "Collects a company's reported financial statements from the SEC for its most recent fiscal years and stores "
    "them in the subject's database.\n"
    "Only companies that file annual reports on form 10-K with the SEC can be collected.\n"
    "Returns a receipt with the company, the periods found, each line item's status, the failed checks and the "
    "sources used, or a status of failed with the reason."
)
COLLECT_DOCUMENTS = (
    "Saves a company's recent annual report sections and notes to the financial statements, results press "
    "releases, executive-change filings, proxy statement and insider transactions as text files under the "
    "subject's folder.\n"
    "Returns the status, the documents written with their kind, path and period, and the documents that could not "
    "be found."
)
COLLECT_PRICE = (
    "Stores a company's latest closing share price and its share split history in the subject's database.\n"
    "Returns the status, the date of the closing price and its source, or a status of failed with the reason."
)
READ_STATEMENT_AS_FILED = (
    "Shows one financial statement of a collected company line by line, exactly as its annual report presents it.\n"
    "Returns the rows; each has position and depth (the line's order and indentation), label (the company's own "
    "wording), concept (the tag, used when proposing a mapping), is_total, negated (the company shows the line with "
    "its sign flipped; value is as tagged), value, unit (as tagged, such as USD, shares or USD/shares), and "
    "assigned_to (the line item it feeds, or null).\n"
    "The rows are empty when that company and fiscal year have not been collected."
)
PROPOSE_MAPPING = (
    "Tests a proposed source for a line item against the filed statements and, if every check passes, saves it and "
    "recomputes the company's figures.\n"
    "The expression may use the company's own tags as well as standard ones: the SEC's company facts carry no "
    "amount for a company's own tag, so its amount comes from the filed statement, from the latest annual report "
    "that shows that year.\n"
    'A debt or short-term-investment line must be assigned to its own line item, never to an "other" bucket, '
    "because the service treats a debt line item with no line as no debt.\n"
    "Returns whether it was accepted and the resulting values keyed by fiscal year.\n"
    "It also returns labels keyed by tag: the labels show the company's wording for each tag, so the caller can "
    "confirm it mapped the line it meant.\n"
    "A refused proposal stores nothing and returns the reasons, with the arithmetic of any failed check, and empty "
    "values."
)
DECLARE_NOT_REPORTED = (
    "Declares that the company does not report an income-statement or cash-flow line item, after checking that no "
    "row of the filed statement in those years carries one of the line item's known tags, and if so saves the "
    "declaration and recomputes the company's figures.\n"
    "The declaration is applied again on every later collection, and only to years where no source is found.\n"
    "Returns whether it was accepted and the fiscal years now not reported. A refused declaration stores nothing "
    "and returns the reasons."
)
RECORD_TEXT_FIGURE = (
    "Records a figure quoted from a saved document, such as guidance in a press release, after checking that the "
    "passage, the number and its scale appear in the document.\n"
    "Recording the same name and period again replaces the earlier figure.\n"
    "Returns whether it was stored, the reason it was refused, and the stored value with its scale applied."
)
READ_DATA = (
    "Reads stored rows from one table of the subject's database, optionally narrowed to one company and to column "
    "values.\n"
    "Returns the rows of the requested page, the total number of matching rows, and whether more rows follow the "
    "page."
)

SUBJECT = "The ticker being researched, such as NKE. Its database receives the data and is the one read."
COMPANY = "The company to work on: the same ticker as subject, or one of its peers, such as LULU."
FISCAL_YEAR = (
    "A fiscal year as a whole number, such as 2025: the company's own name for the year. "
    "Two companies can give the same twelve months different names, so compare companies on period_end."
)
STATEMENT = f"Which statement to show: one of {', '.join(read.STATEMENT_TABLES)}."
LINE_ITEM = f"The line item to fill: one of {', '.join(mappings.MAPPABLE_LINE_ITEMS)}."
EXPRESSION = (
    "The concept values from read_statement_as_filed that make up the line item: one concept such as "
    "us-gaap:GrossProfit, or concepts joined by + and -. Never a number."
)
DECLARED_LINE_ITEM = (
    f"The line item the company does not report: one of {', '.join(declarations.DECLARABLE_LINE_ITEMS)}."
)
DECLARATION_YEAR_FROM = "The first fiscal year the declaration covers, or null for every year up to fiscal_year_to."
DECLARATION_YEAR_TO = "The last fiscal year the declaration covers, or null for every year from fiscal_year_from."
FISCAL_YEAR_FROM = "The first fiscal year the mapping covers, or null for every year up to fiscal_year_to."
FISCAL_YEAR_TO = "The last fiscal year the mapping covers, or null for every year from fiscal_year_from."
FIGURE_NAME = "A short name for the figure, such as revenue_guidance."
PERIOD = (
    "The period the figure is for, written as FY2026 or FY2026 Q4, where the fiscal year is the company's own "
    "name for the year. The figure is identified by its name and period together, so use the same spelling each "
    "time."
)
NUMBER_AS_WRITTEN = (
    "The number exactly as the document writes it, such as 12.5, 11,697 or (0.14), without the scale word."
)
SCALE = (
    f"The scale the document gives the number in: one of {', '.join(text_figures.SCALES)}. "
    "Use units for percentages and per-share figures."
)
UNIT = f"The figure's unit: one of {', '.join(text_figures.UNITS)}."
DOCUMENT = (
    "The path of a saved document under the subject's folder, as collect_documents reports it, "
    "such as tickers/NKE/.raw/documents/NKE/press-release-2026-06-30.md."
)
PASSAGE = "The sentence or table row containing the number, copied word for word from the document."
SCALE_PASSAGE = (
    "A table heading copied from the document that states the scale, such as (Dollars in millions), "
    "when the passage itself does not; otherwise null."
)
TABLE = f"The table to read; one of {'; '.join(TABLE_CONTENTS)}."
TICKER_FILTER = (
    "Only rows for this company, the subject or a peer; null for every company in the database. "
    "This is the usual way to pick one company."
)
USEFUL_FILTER_COLUMNS = (
    "The most useful: line_item (such as revenue), fiscal_year (the company's own name for the year, such as "
    "2025), period_type (FY, Q or TTM), status (resolved, computed, unmapped, mismatch or not_reported, which "
    "means the company has no such line and the value is empty) and metric."
)
FILTERS = (
    "Only rows whose columns equal these values; column names are the keys of the rows returned, and a "
    f"null value matches an empty column. {USEFUL_FILTER_COLUMNS}"
)
QUERY_FILTERS = (
    "Any other query parameter keeps only rows whose column of that name equals its value; column names are the "
    "keys of the rows returned. Each parameter may be given once, and an empty column cannot be selected. "
    f"{USEFUL_FILTER_COLUMNS}"
)
LIMIT = f"The most rows to return, from 1 to {read.MAXIMUM_ROWS}; larger values return {read.MAXIMUM_ROWS}."
OFFSET = "How many matching rows to skip before the first one returned."
