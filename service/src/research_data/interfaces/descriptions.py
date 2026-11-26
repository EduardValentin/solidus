from research_data.usecases import breakdowns, declarations, mappings, projections, read, report_tables, text_figures

INSTRUCTIONS = (
    "Collects US-listed companies' SEC filings, prices and documents into one database per researched ticker. "
    "The collecting tools return a receipt, never the data; read the data back with read_data. "
    "A report's tables of figures are written by place_tables, never typed, and check_report checks every "
    "figure the report writes with a currency sign, a percent sign, a scale or per-share wording. "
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
    "projections: one row per stored projection case (the case is in the column scenario) with its stage, the ten "
    "assumptions, the base fiscal year, the closing price and its date, the year-five share price and the yearly return",
    "projection_years: each stored case (the case is in the column scenario) with its base year (year_offset 0) and "
    "its five projected years, with revenue, net income, free cash flow, share count, earnings per share and dividend per share",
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
    "For a document saved with save_web_document, only a fingerprint of the passage is stored, with the page's "
    "address and the time it was saved, never its words.\n"
    "Recording the same name and period again replaces the earlier figure. A subject that has not been collected "
    "is refused.\n"
    "Returns whether it was stored, the reason it was refused, and the stored value with its scale applied."
)
PROPOSE_BREAKDOWN = (
    "Tests a proposed breakdown of a company's revenue by segment, region, product or sales channel and, if it "
    "adds up, saves it and recomputes the company's figures.\n"
    "A breakdown says which rows of the segments table make up one table. Read the segments rows of the latest "
    "annual report with read_data first: the segments table also holds quarterly reports' rows, so narrow it to "
    "the accession of the latest 10-K in the filings table. Each row's dimensions is a list of entries of the form "
    "[axis, member tag, member label], and a member's tags are the second entries of one row's dimensions: one tag "
    "for a row broken down by one axis, two for a row broken down by two.\n"
    "The members must add up to the company's revenue in every fiscal year the breakdown covers, so a corporate "
    "or eliminations row that the company counts in its total is a member too. Regions mixed with products do not "
    "add up and are refused.\n"
    "A saved breakdown is applied again on every later collection, and its figures are stored in "
    "breakdown_figures and shown by its table: segments fills revenue_by_segment, regions revenue_by_region, "
    "products revenue_by_product and channels revenue_by_channel.\n"
    "Proposing the same name again replaces the saved breakdown only in the fiscal years the new one covers; "
    "other years keep theirs. A company's segments change over time, so a breakdown often has to be proposed for "
    "one range of years at a time.\n"
    "Returns whether it was accepted, each member's revenue in US dollars keyed by fiscal year, and the company's "
    "label for each member's rows, so the caller can confirm it chose the rows it meant.\n"
    "A refused proposal stores nothing and returns the reasons, such as a member with no figure or the two sums "
    "that differ, and empty values."
)
COMPUTE_PROJECTIONS = (
    "Projects a company's next five fiscal years from the assumptions you choose and stores the result as one "
    "case, bull, base or bear, in the subject's database. The projected company is the subject itself.\n"
    "Revenue compounds at a yearly growth that moves in equal steps from the year-one to the year-five "
    "assumption. Net income and free cash flow are revenue times a margin that moves the same way. The diluted "
    "share count compounds at its yearly change, and earnings per share is net income over the share count. The "
    "dividend per share starts at the year-one amount and grows at its yearly rate. The year-five share price is "
    "year-five earnings per share times the price-to-earnings multiple, and is empty when those earnings are zero "
    "or negative. The yearly return is the year-five share price plus the five years' dividends per share, over "
    "the stored closing price, to the power of one fifth, less one.\n"
    "You choose the assumptions and never a result: every figure that follows is computed from them. The base is "
    "the company's latest fiscal year in the database, and the price is its stored closing price, so the "
    "subject must have been collected with collect_company and collect_price first. Computing a case again "
    "replaces the stored one.\n"
    "Returns whether it was accepted, the reasons, the case and stage, the base fiscal year, the price and its "
    "date, and the year-five revenue in US dollars, not millions, earnings per share, share price and yearly return. The stored years are read "
    "with read_data from projection_years, and the three projection tables show them in a report.\n"
    "A refused call stores nothing and names every problem, such as an assumption that is missing, not a number "
    "or out of range, assumptions that give figures of 1e15 or more, a case or stage that does not exist, a subject that has not been collected, or a closing "
    "price, revenue or diluted share count that is missing."
)
READ_TABLE = (
    "Builds one table of figures from the subject's database and returns it as Markdown, exactly as place_tables "
    "would write it into a report. Use it to see a table before placing it. It changes nothing.\n"
    "Amounts are in millions of US dollars, share counts in millions to one decimal, per-share figures in dollars "
    "to the cent and "
    "percentages to one decimal. A line the company does not report reads not reported, and a line the service "
    "could not fill reads —.\n"
    "Returns the table's name and its Markdown.\n"
    "A table that does not exist or that the data cannot fill, such as a breakdown that was never saved or a "
    "quarter that is not stored, returns an error that says why."
)
PLACE_TABLES = (
    "Writes the built tables into a report between its table markers. A marker is a pair of comment lines that a "
    "reader of the rendered report does not see: <!-- table: income_statement --> on a line of its own where the "
    "table belongs, and <!-- end table --> on a later line. Write the pair with nothing between them; the service "
    "fills the space. A marker names its table as read_table does, such as <!-- table: quarter_results FY2026Q2 -->. "
    "Never type a table of figures by hand.\n"
    "Only the text between the markers changes; every other byte of the report stays as it was, and a table "
    "edited by hand is built again.\n"
    "Returns the tables placed, the tables whose text changed, and problems: a sentence for each marker whose "
    "table cannot be built. That marker is left as it was and the other tables are still placed.\n"
    "A report that is not a Markdown file in the subject's folder, or a subject that has not been collected, "
    "returns an error that says why."
)
CHECK_REPORT = (
    "Checks a report and changes nothing, neither the report nor the database.\n"
    "Every table marker must hold the table as it would be built now. Every figure the report cites outside its "
    "tables must equal a figure in a built table placed in one of the subject's reports, or a figure recorded with "
    "record_text_figure, once rounded to the precision the report writes. A table placed in a report supports a "
    "figure only while it matches the table as built now; a table that is out of date in any report supports "
    "nothing until place_tables is run on that report. A cited figure is a number written with "
    "a currency sign, a percent sign, a scale such as million or billion, or per share; a number written with "
    "none of those marks is not checked, so every amount in a sentence or in a table of your own carries its own "
    "unit.\n"
    "How to write a figure so that it can be checked: write the scale with every amount, such as $46.4 billion. "
    "A number never takes its scale from a neighbour, so write $1.5 billion to $2.0 billion, not $1.5 to $2.0 "
    "billion. Write per-share amounts to the cent, such as $2.10 per share; a dollar amount with no scale is "
    "compared with per-share figures only when it is written to the cent in a sentence about per-share amounts, "
    "such as one that names EPS or a dividend. Figures are read across wrapped lines, so a number at the end of a "
    "line takes its percent sign or scale from the start of the next.\n"
    "Returns the status, pass or fail, and the findings, each with the line number, the text and the problem. A "
    "marker's problem is that the table is not placed or is out of date (run place_tables), or why it cannot be "
    "built. A cited figure's problem is one of these:\n"
    f"- {report_tables.UNSUPPORTED}: the figure matches nothing; correct it, place the table that holds it, or "
    "record it from its document with record_text_figure. A dollar amount with no scale is compared with "
    "per-share figures only when it is written to the cent in a sentence about per-share amounts, so write a "
    "per-share amount as $2.10 per share.\n"
    f"- {report_tables.UNREADABLE_SCALE}: the word after the amount is not a scale the service reads; write "
    "thousand, million, billion or trillion in full.\n"
    f"- {report_tables.AMBIGUOUS_SCALE}: the amount has no scale of its own but is joined to a later amount "
    "that has one, as $1.5 is in $1.5 to $2.0 billion; write its own scale, as in $1.5 billion to $2.0 billion, or "
    "per share after it.\n"
    f"- {report_tables.IN_A_STALE_TABLE.format(spec='<table>', report='<report>')}: the figure matches nothing "
    "current, but the named table, placed in the named report, would hold it once that report's tables are placed "
    "again.\n"
    f"- {report_tables.UNIT_IN_HEADING}: a cell of a table you wrote holds only a number while the table's "
    "header row, the row's label or a bracket in the line just above the table names a unit, such as ($ millions); "
    "write the unit in the cell, as in $46,398 million. A pasted copy of a built table is reported this way: place "
    "a built table with its marker, never copy it.\n"
    "A report that is not a Markdown file in the subject's folder, or a subject that has not been collected, "
    "returns an error that says why."
)
SAVE_WEB_DOCUMENT = (
    "Fetches one web page or PDF, such as a call transcript or a results presentation on a company's investor "
    "site, turns it into text and saves it in the subject's .raw folder, which is never committed, so that "
    "record_text_figure can quote it. Use it only for material the company itself published, or a transcript of "
    "its own call; SEC filings are saved by collect_documents instead.\n"
    "The answer never holds the text: read the saved file at the path returned. The documents table keeps the "
    "page's address and the time it was saved, and a figure recorded from it keeps a fingerprint of its passage, "
    "never the words.\n"
    "Saving the same name again replaces the earlier file.\n"
    "Returns saved, the reason for a refusal, the path and the number of words. A refusal returns saved false "
    "and the reason, such as a subject that has not been collected, a page that cannot be reached, an address on "
    "this machine or a private network, a page that is neither text nor a PDF, or one that holds almost no text; "
    "nothing is saved."
)
UPDATE_INDEX = (
    "Rebuilds tickers.json and INDEX.md at the top of the repository from the databases under tickers/. Each "
    "entry has the company, its SEC identifier, the latest period collected, the date collected, the peers and "
    "the reports present.\n"
    "A ticker folder with no database is left out of both files, so an entry written by hand or by another tool "
    "is removed.\n"
    "A file is written only when its contents change.\n"
    "Returns the tickers listed, the files written, and the tickers skipped because their database could not be "
    "read."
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
    "The path of a saved document under the subject's folder, as collect_documents or save_web_document reports "
    "it, such as tickers/NKE/.raw/documents/NKE/press-release-2026-06-30.md."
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
BREAKDOWN_NAME = (
    f"Which breakdown: one of {', '.join(breakdowns.BREAKDOWN_NAMES)}. Each fills its own table: segments fills "
    "revenue_by_segment, regions revenue_by_region, products revenue_by_product and channels revenue_by_channel."
)
BREAKDOWN_MEMBERS = (
    "The members in the order the table shows them. Each is an object with name, the row's name in the table, "
    "such as NIKE Brand, and tags, a list holding the second entry of each of one segments row's dimensions, "
    'such as ["nke:NIKEBrandMember"]. A member is never given a number.'
)
MEMBER_NAME = "The member's name as the table shows it, such as NIKE Brand."
MEMBER_TAGS = "The second entry of each of one segments row's dimensions, such as nke:NIKEBrandMember."
BREAKDOWN_MEMBERS_SCHEMA = {
    "type": "array",
    "items": {
        "type": "object",
        "properties": {
            "name": {"type": "string", "description": MEMBER_NAME},
            "tags": {"type": "array", "items": {"type": "string"}, "description": MEMBER_TAGS},
        },
        "required": ["name", "tags"],
    },
}
BREAKDOWN_YEAR_FROM = "The first fiscal year the breakdown covers, or null for every year up to fiscal_year_to."
BREAKDOWN_YEAR_TO = "The last fiscal year the breakdown covers, or null for every year from fiscal_year_from."
REPORT_TABLE_NAMES = (
    f"one of {', '.join(report_tables.TABLE_NAMES)}. quarterly_results shows the latest eight quarters side by "
    f"side, and {report_tables.QUARTER_TABLE} one quarter beside the same quarter a year earlier. The revenue_by_ "
    "tables need a breakdown saved with "
    "propose_breakdown, and the peer_ tables set the subject beside the peers collected into its database. "
    f"The three projection tables need the cases stored with compute_projections; {report_tables.PROJECTION_CASE_TABLE} "
    "shows one case"
)
REPORT_TABLE = (
    f"The table to build: {REPORT_TABLE_NAMES}. {report_tables.QUARTER_TABLE} also takes a quarter after a space, "
    f"such as {report_tables.QUARTER_TABLE} FY2026Q2, where the fiscal year is the company's own name for the year. "
    f"{report_tables.PROJECTION_CASE_TABLE} also takes a case, such as {report_tables.PROJECTION_CASE_TABLE} base."
)
REPORT_TABLE_PATH = f"The table to build: {REPORT_TABLE_NAMES}."
REPORT_TABLE_ARGUMENT = (
    f"The quarter for {report_tables.QUARTER_TABLE}, such as FY2026Q2, where the fiscal year is the company's own "
    f"name for the year, or the case for {report_tables.PROJECTION_CASE_TABLE}, one of "
    f"{', '.join(projections.PROJECTION_CASES)}. No other table takes one."
)
PROJECTION_CASE = f"The case to store: one of {', '.join(projections.PROJECTION_CASES)}."
PROJECTION_STAGE = (
    f"The stage of the case: one of {', '.join(projections.PROJECTION_STAGES)}. Use proposed for assumptions "
    "you propose or the owner is still discussing. Use settled only after the owner has agreed to this case's "
    "assumptions; the assumptions table then states that the owner settled them."
)
ASSUMPTION_DESCRIPTIONS = {
    "revenue_growth_pct_year1": "Growth of revenue against the prior year in the first projected year, as a percent: "
                                "8.5 means 8.5%. Accepted: above -100 and at most 1000.",
    "revenue_growth_pct_year5": "Growth of revenue against the prior year in the fifth projected year, as a percent: "
                                "5 means 5%. The years between move in equal steps. Accepted: above -100 and at most 1000.",
    "net_margin_pct_year1": "Net income as a percent of revenue in the first projected year: 12 means 12%. Accepted: -100 to 100.",
    "net_margin_pct_year5": "Net income as a percent of revenue in the fifth projected year: 14 means 14%. The years "
                            "between move in equal steps. Accepted: -100 to 100.",
    "fcf_margin_pct_year1": "Free cash flow as a percent of revenue in the first projected year: 10 means 10%. Accepted: -100 to 100.",
    "fcf_margin_pct_year5": "Free cash flow as a percent of revenue in the fifth projected year: 12 means 12%. The "
                            "years between move in equal steps. Accepted: -100 to 100.",
    "share_count_change_pct": "Yearly percent change of the diluted share count, negative when buybacks shrink it: "
                              "-1.5 means 1.5% fewer shares each year. Accepted: above -100 and at most 1000.",
    "dividend_per_share_year1": "The dividend per share of the first projected year in US dollars, such as 1.20; 0 "
                                "for a company that pays none. Accepted: 0 to 1000000.",
    "dividend_growth_pct": "Yearly percent growth of the dividend per share: 6 means 6%. Accepted: above -100 and at most 1000.",
    "pe_year5": "The price-to-earnings multiple applied to year-five earnings per share, such as 22. Accepted: above 0 and at most 1000.",
}
PROJECTION_ASSUMPTIONS = (
    f"The ten assumptions, each a number: {', '.join(projections.ASSUMPTION_NAMES)}. A percent is written as a "
    "number, so 8.5 means 8.5%."
)
PROJECTION_ASSUMPTIONS_SCHEMA = {
    "type": "object",
    "properties": {name: {"type": "number", "description": ASSUMPTION_DESCRIPTIONS[name]}
                   for name in projections.ASSUMPTION_NAMES},
    "required": list(projections.ASSUMPTION_NAMES),
    "additionalProperties": False,
}
REPORT = (
    "The report's path from the top of the repository, such as tickers/NKE/financials.md: a Markdown file in the "
    "subject's folder, outside its .raw folder."
)
WEB_ADDRESS = "The page's full web address, starting with https:// or http://."
WEB_DOCUMENT_NAME = (
    "A short name for the saved file, of letters, digits, dots and dashes, such as q4-fy2026-call. "
    "The text is saved as that name with .md added."
)
