from solidus.collection.ports.facade import (
    DECLARABLE_LINE_ITEMS,
    MAPPABLE_LINE_ITEMS,
    MAXIMUM_ROWS,
    PROJECTION_CASES,
    PROJECTION_STAGES,
    SCALES,
    STATEMENT_TABLES,
    UNITS,
)
from solidus.kernel.facade import (
    ASSUMPTION_NAMES,
    BREAKDOWN_NAMES,
    LENSES,
    NODE_UNITS,
    PROJECTION_CASE_TABLE,
    QUARTER_TABLE,
    REQUIRED_NODES,
    TABLE_NAMES,
)

INSTRUCTIONS = (
    "Collects US-listed companies' SEC filings, prices and documents into one database that holds every company. "
    "The collecting tools return a receipt, never the data; read the data back with read_data. "
    "Calls for different companies run side by side; one writing call at a time holds a company."
)

TABLE_CONTENTS = (
    "companies: every company the service knows, with its SIC code, whether it is a favourite, and when it was collected, first loaded and last refreshed",
    "peer_links: which companies are linked as peers of which",
    "income_statement, balance_sheet, cash_flow: annual line items of that statement",
    "quarters: quarterly and trailing-twelve-month line items",
    "metrics: ratios and growth figures computed from the line items; inputs_not_reported names the inputs counted as zero because "
    "the company does not report that line (only long_term_debt, current_debt and short_term_investments ever are)",
    "segments: revenue and other figures broken down by segment, geography or product",
    "filed_statement: statements as the company presented them",
    "mappings: saved sources for line items",
    "declarations: line items declared not reported with declare_not_reported, with the fiscal years each covers",
    "no_breakdown_declarations: breakdown names declared with declare_no_breakdown as not reported",
    "breakdowns: saved breakdowns of revenue by segment, region, product or channel, with their members and the "
    "fiscal years each covers",
    "breakdown_figures: each breakdown member's amount, share of the total and growth against the prior year, "
    "by fiscal year",
    "checks: results of the checks against the filed statements",
    "year_end_changes: each move of the fiscal year end, with the fiscal years on either side, the day the first ended "
    "and the days the second started and ended; the days in between are the transition period and are in no fiscal year",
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
    "them in the database.\n"
    "Only companies that file annual reports on form 10-K with the SEC can be collected.\n"
    "It also saves each revenue breakdown that one axis of the filed rows settles by adding up to revenue, and "
    "names them in chosen_breakdowns.\n"
    "Returns a receipt with the company, the periods found, each line item's status, the failed checks and the "
    "sources used, or a status of failed with the reason."
)
COLLECT_DOCUMENTS = (
    "Saves a company's recent annual report sections and notes to the financial statements, results press "
    "releases, executive-change filings, proxy statement and insider transactions as text files under the "
    "company's folder of saved documents.\n"
    "Returns the status, the documents written with their kind, path and period, and the documents that could not "
    "be found."
)
COLLECT_PRICE = (
    "Stores a company's latest closing share price and its share split history in the database.\n"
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
DECLARE_NO_BREAKDOWN = (
    "Declares that a company reports no revenue breakdown of one kind (segments, regions, products or channels), "
    "so open_company stops listing it as a gap.\n"
    "Use it only when the latest annual report has no rows for that kind or none of them add up to revenue.\n"
    "Returns whether it was accepted, or every reason it was refused."
)
RECORD_TEXT_FIGURE = (
    "Records a figure quoted from a saved document, such as guidance in a press release, after checking that the "
    "passage, the number and its scale appear in the document.\n"
    "For a document saved with save_web_document, only a fingerprint of the passage is stored, with the page's "
    "address and the time it was saved, never its words.\n"
    "Recording the same name and period again replaces the earlier figure. A company that has not been collected "
    "is refused.\n"
    "Returns whether it was stored, the reason it was refused, and the stored value with its scale applied."
)
PROPOSE_BREAKDOWN = (
    "Tests a proposed breakdown of a company's revenue by segment, region, product or sales channel and, if it "
    "adds up, saves it and recomputes the company's figures.\n"
    "A collection saves a breakdown by itself when one axis adds up; propose one only for a name open_company "
    "still lists as a gap, or to replace one.\n"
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
    "case, bull, base or bear.\n"
    "Revenue compounds at a yearly growth that moves in equal steps from the year-one to the year-five "
    "assumption. Net income and free cash flow are revenue times a margin that moves the same way. The diluted "
    "share count compounds at its yearly change, and earnings per share is net income over the share count. The "
    "dividend per share starts at the year-one amount and grows at its yearly rate. The year-five share price is "
    "year-five earnings per share times the price-to-earnings multiple, and is empty when those earnings are zero "
    "or negative. The yearly return is the year-five share price plus the five years' dividends per share, over "
    "the stored closing price, to the power of one fifth, less one.\n"
    "You choose the assumptions and never a result: every figure that follows is computed from them. The base is "
    "the company's latest fiscal year in the database, and the price is its stored closing price, so the "
    "company must have been collected with collect_company and collect_price first. Computing a case again "
    "replaces the stored one.\n"
    "Returns whether it was accepted, the reasons, the case and stage, the base fiscal year, the price and its "
    "date, and the year-five revenue in US dollars, not millions, earnings per share, share price and yearly return. The stored years are read "
    "with read_data from projection_years, and read_table builds the three projection tables from them.\n"
    "A refused call stores nothing and names every problem, such as an assumption that is missing, not a number "
    "or out of range, assumptions that give figures of 1e15 or more, a case or stage that does not exist, a company that has not been collected, or a closing "
    "price, revenue or diluted share count that is missing."
)
READ_TABLE = (
    "Builds one table of figures for a company and returns it as Markdown. It changes nothing.\n"
    "Amounts are in millions of US dollars, share counts in millions to one decimal, per-share figures in dollars "
    "to the cent and "
    "percentages to one decimal. A line the company does not report reads not reported, and a line the service "
    "could not fill reads —.\n"
    "Returns the table's name and its Markdown.\n"
    "A table that does not exist or that the data cannot fill, such as a breakdown that was never saved or a "
    "quarter that is not stored, returns an error that says why."
)
SAVE_WEB_DOCUMENT = (
    "Fetches one web page or PDF, such as a call transcript or a results presentation on a company's investor "
    "site, turns it into text and saves it under the company's folder of saved documents, so that "
    "record_text_figure can quote it. Use it only for material the company itself published, or a transcript of "
    "its own call; SEC filings are saved by collect_documents instead.\n"
    "The answer never holds the text: read the saved file at the path returned. The documents table keeps the "
    "page's address and the time it was saved, and a figure recorded from it keeps a fingerprint of its passage, "
    "never the words.\n"
    "Saving the same name again replaces the earlier file.\n"
    "Returns saved, the reason for a refusal, the path and the number of words. A refusal returns saved false "
    "and the reason, such as a company that has not been collected, a page that cannot be reached, an address on "
    "this machine or a private network, a page that is neither text nor a PDF, or one that holds almost no text; "
    "nothing is saved."
)
READ_DATA = (
    "Reads stored rows from one table of the database, optionally narrowed to one company and to column "
    "values.\n"
    "Returns the rows of the requested page, the total number of matching rows, and whether more rows follow the "
    "page."
)

COMPANY = "The company's ticker, such as NKE."
FISCAL_YEAR = (
    "A fiscal year as a whole number, such as 2025: the company's own name for the year. "
    "Two companies can give the same twelve months different names, so compare companies on period_end."
)
STATEMENT = f"Which statement to show: one of {', '.join(STATEMENT_TABLES)}."
LINE_ITEM = f"The line item to fill: one of {', '.join(MAPPABLE_LINE_ITEMS)}."
EXPRESSION = (
    "The concept values from read_statement_as_filed that make up the line item: one concept such as "
    "us-gaap:GrossProfit, or concepts joined by + and -. Never a number."
)
DECLARED_LINE_ITEM = (
    f"The line item the company does not report: one of {', '.join(DECLARABLE_LINE_ITEMS)}."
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
    f"The scale the document gives the number in: one of {', '.join(SCALES)}. "
    "Use units for percentages and per-share figures."
)
UNIT = f"The figure's unit: one of {', '.join(UNITS)}."
DOCUMENT = (
    "The path of a saved document of this company, as collect_documents or save_web_document reports it, such as "
    "NKE/press-release-2026-06-30.md."
)
PASSAGE = "The sentence or table row containing the number, copied word for word from the document."
SCALE_PASSAGE = (
    "A table heading copied from the document that states the scale, such as (Dollars in millions), "
    "when the passage itself does not; otherwise null."
)
TABLE = f"The table to read; one of {'; '.join(TABLE_CONTENTS)}."
TICKER_FILTER = (
    "Only rows for this company; null for every company. This is the usual way to pick one company."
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
LIMIT = f"The most rows to return, from 1 to {MAXIMUM_ROWS}; larger values return {MAXIMUM_ROWS}."
OFFSET = "How many matching rows to skip before the first one returned."
DECLARED_BREAKDOWN_NAME = f"Which breakdown the company does not report: one of {', '.join(BREAKDOWN_NAMES)}."
BREAKDOWN_NAME = (
    f"Which breakdown: one of {', '.join(BREAKDOWN_NAMES)}. Each fills its own table: segments fills "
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
    f"one of {', '.join(TABLE_NAMES)}. quarterly_results shows the latest eight quarters side by "
    f"side, and {QUARTER_TABLE} one quarter beside the same quarter a year earlier. The revenue_by_ "
    "tables need a breakdown saved with "
    "propose_breakdown, and the peer_ tables set the company beside the companies linked to it as peers. "
    f"The three projection tables need the cases stored with compute_projections; {PROJECTION_CASE_TABLE} "
    "shows one case"
)
REPORT_TABLE = (
    f"The table to build: {REPORT_TABLE_NAMES}. {QUARTER_TABLE} also takes a quarter after a space, "
    f"such as {QUARTER_TABLE} FY2026Q2, where the fiscal year is the company's own name for the year. "
    f"{PROJECTION_CASE_TABLE} also takes a case, such as {PROJECTION_CASE_TABLE} base."
)
REPORT_TABLE_PATH = f"The table to build: {REPORT_TABLE_NAMES}."
REPORT_TABLE_ARGUMENT = (
    f"The quarter for {QUARTER_TABLE}, such as FY2026Q2, where the fiscal year is the company's own "
    f"name for the year, or the case for {PROJECTION_CASE_TABLE}, one of "
    f"{', '.join(PROJECTION_CASES)}. No other table takes one."
)
PROJECTION_CASE = f"The case to store: one of {', '.join(PROJECTION_CASES)}."
PROJECTION_STAGE = (
    f"The stage of the case: one of {', '.join(PROJECTION_STAGES)}. Use proposed for assumptions "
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
    f"The ten assumptions, each a number: {', '.join(ASSUMPTION_NAMES)}. A percent is written as a "
    "number, so 8.5 means 8.5%."
)
PROJECTION_ASSUMPTIONS_SCHEMA = {
    "type": "object",
    "properties": {name: {"type": "number", "description": ASSUMPTION_DESCRIPTIONS[name]}
                   for name in ASSUMPTION_NAMES},
    "required": list(ASSUMPTION_NAMES),
    "additionalProperties": False,
}
WEB_ADDRESS = "The page's full web address, starting with https:// or http://."
WEB_DOCUMENT_NAME = (
    "A short name for the saved file, of letters, digits, dots and dashes, such as q4-fy2026-call. "
    "The text is saved as that name with .md added."
)
LIST_COMPANIES = (
    "Lists every company the service knows, with its depth, its data age and the jobs waiting for it.\n"
    "Returns one entry per company, favourites first, then by ticker: ticker, name, favourite, depth, loaded_at, "
    "refreshed_at, warning, jobs, attention, the sentences saying what needs the owner, and revenue.")
SEARCH_COMPANIES = (
    "Searches the SEC's list of companies by ticker and by name.\n"
    "Returns up to twenty matches, the exact ticker first, each with its ticker, name and whether it is loaded.")
REQUEST_LOAD = (
    "Asks for a company to be loaded and answers at once with the job that loads it.\n"
    "Follow the job with the job operation. A ticker the SEC does not list, or a company with no form 10-K, is refused.")
REQUEST_REFRESH = (
    "Asks for a known company's data to be collected again and answers at once with the job.\n"
    "Follow the job with the job operation. A company that is not known is refused as not found.")
OPEN_COMPANY = (
    "Shows a company's status, and queues a refresh when its data is more than seven days old.\n"
    "Returns the company's list entry, with its attention sentences and revenue, then its gaps, what waits for "
    "the owner, and a sentence for each move of its fiscal year end.")
SET_FAVOURITE = (
    "Marks or unmarks a company as a favourite.\nReturns the ticker and whether it is now a favourite.")
ADD_PEER = (
    "Links a company as a peer of another, and queues the peer's load when it is not loaded.\n"
    "Returns both tickers, linked true, and the job that loads the peer, or null when none was needed.")
REMOVE_PEER = "Removes a peer link and leaves the peer loaded.\nReturns both tickers and linked false."
JOB = (
    "Shows one job: its kind, company, status, progress and error.\n"
    "Returns its id, kind, company, status, progress, error and the moments it was created, started and finished.")
SEARCH_QUERY = "Part of a ticker or of a company's name; an empty query finds nothing."
PEER = "The ticker of the company to link as a peer, or to unlink."
FAVOURITE_MARK = "true to mark the company as a favourite, false to unmark it."
JOB_ID = "The job's number, as an earlier answer gave it."
LIST_FIGURES = (
    "Lists every figure a company has, each with its address, its label and its unit, and no values.\n"
    "Returns one entry per address: the address (company, source, name, period_type), the label and the unit. "
    "Give an address to resolve_figure to read its values. A company that is not loaded lists nothing.")
RESOLVE_FIGURE = (
    "Shows one figure of a company by its address: its label, its unit and its value for each period, each with a status.\n"
    "Returns the address, the label, the unit and the points, each with its fiscal year, fiscal quarter, period end, "
    "value and status. Values are the stored numbers, not scaled. A company, source or name that does not exist is "
    "refused with a sentence that says which.")
FIGURE_SOURCE = (
    "Where the figure comes from: line_item, metric, breakdown, text_figure, kpi or projection.")
FIGURE_NAME = (
    "The figure's name, as list_figures shows it. A breakdown member is written <breakdown>/<member>, such as "
    "segments/North America. A projection figure is written <case>/<figure>, such as base/revenue.")
FIGURE_PERIOD_TYPE = (
    "The kind of period the figure covers: FY for a fiscal year, Q for a quarter, TTM for the trailing twelve months.")
EXPLAIN_FIGURE = (
    "Explains one figure of a company: what it means, how it was worked out, and where its latest value sits in the "
    "company's history and among its peers.\n"
    "Returns its label, unit and stored explanation, a metric's worked formula, the history and each linked peer's "
    "value.")
LIST_EXPLANATIONS = (
    "Lists the stored explanations of one kind, such as panel types or statuses.\n"
    "Returns each entry's key, label and texts, and how many more there are after this part.")
EXPLANATION_KIND = "One of line_item, metric, breakdown, source, panel_type, judgment_level or status."
EXPLANATION_LIMIT = "How many entries to return, from 1 to 200."
EXPLANATION_OFFSET = "How many entries to skip."
COMPANY_LAYOUT = (
    "Shows a company's page: its layout template and every panel on it, in place.\n"
    "Use it to find panel ids or see what a page holds. Returns template, grid, latest year and quarter, tabs, "
    "panels in order with tab, level, sizes and basis (whether they follow the period switch), hidden panels, "
    "every panel's defaults, and more, how many follow.")
LIST_PANEL_LINES = (
    "Lists what a company's page names: its shown panels, their series and the rows of their tables, without values.\n"
    "Use it to find which panel shows a figure. Each line has panel_id, tab, panel, label, kind, key, row, "
    "abbreviations and annual_only, true where the figure has no quarters. Returns lines and more, how many "
    "follow.")
PANEL_LINES_LIMIT = "The most lines to return, from 1 to 1000."
PANEL_DATA = (
    "Computes one panel's data for a company from stored figures.\n"
    "Returns periods, series with points, members, a table, its gaps in one line, why nothing is available, and "
    "the headline: the latest period's value or the last known. Quarterly balance-sheet amounts compare with "
    "the previous quarter's end, all else with a year earlier.")
SAVE_PANEL = (
    "Saves a panel on a company's page, replacing the company's panel with the same key.\n"
    "Use it to add a table or chart. Returns the stored description; a refusal lists every reason and what "
    "would pass.")
REPLACE_PANEL = (
    "Replaces one panel, of a company or of a layout template, by its id.\n"
    "Use it to change a panel on a page; a template panel changes for every company following it. Owner and key "
    "stay. Returns the stored description, or every reason for refusing.")
REMOVE_PANEL = (
    "Removes one panel by its id.\n"
    "Use it to take a panel off a page; a template panel goes for every company following it. Returns the id and "
    "removed true, also when it was already gone.")
ARRANGE_LAYOUT = (
    "Stores how one company's page is arranged: the order of its panels, their tabs, their levels of detail, their "
    "titles and which are hidden.\n"
    "What is not named stays as it is. A reset applies before the rest. Changes no template. Returns the layout, or "
    "every reason for refusing.")
ARRANGEMENT = (
    "The panels to change, each with panel_id (from company_layout) and any of level (glance, trend or all_data), "
    "tab (overview, growth-returns, cash-debt, sales-mix, statements, peers or insiders), title and hidden (true or "
    "false). A null level, tab or title returns to the default. A panel that changes tab stands last unless the "
    "order names it.")
PANEL_ORDER = "Panel ids from first to last. Panels shown on the page and left out follow in their present order."
LAYOUT_RESET = "True returns every panel to its default place, level and tab. Titles and hidden panels stay."
PANEL = (
    "The panel: key, type (line, bar, bar_line, table, figure, assumption_actual or built_table), title, optional "
    "level (glance, trend or all_data), optional tab (overview, growth-returns, cash-debt, sales-mix, statements, "
    "peers or insiders; a new panel without one goes to overview), and series, each with a key and a figure (source, name) or a formula with "
    "inputs, label and unit. A built_table takes table and argument instead of series."
)
PANEL_ID = "The panel's id, as company_layout gives it."
PANEL_PERIOD_TYPE = (
    "FY for fiscal years, Q for quarters or TTM. A series that pins its own period type ignores it, and a panel "
    "with only annual figures answers with its years."
)
PANEL_PERIODS = "The most periods to return, the latest ones, from 1 to 200."
LAYOUT_LIMIT = "The most panels to return, from 1 to 200."
LAYOUT_OFFSET = "How many panels to skip before the first one returned."
LIST_LAYOUT_TEMPLATES = (
    "Lists the layout templates, each with its number of panels and of companies following it.\n"
    "Use it to find a template id. Returns templates, each with id, name and whether it is the default, and how "
    "many more follow.")
LAYOUT_TEMPLATE = (
    "Shows one layout template with its panels.\n"
    "Use it before arranging a template. Returns its name, whether it is the default, the companies following it, "
    "the grid and its panels in order.")
CREATE_LAYOUT_TEMPLATE = (
    "Creates a layout template, empty or as a copy of another.\n"
    "A name that exists answers with that template and created false. Returns the template, or every reason for "
    "refusing.")
UPDATE_LAYOUT_TEMPLATE = (
    "Renames a layout template, marks it as the default, or stores the order, levels, tabs and titles of its panels.\n"
    "What is not given stays. Every company following it shows the change. Returns the template, or every reason "
    "for refusing.")
DELETE_LAYOUT_TEMPLATE = (
    "Deletes a layout template and returns its companies to the default.\n"
    "The default and Standard are refused. Returns the companies returned, none when it was already gone.")
CHOOSE_LAYOUT_TEMPLATE = (
    "Chooses the layout template a company's page follows.\n"
    "Choosing the default follows whichever is the default later. Overrides of panels outside the template are "
    "dropped; the company's own panels stay. Returns the layout.")
SAVE_LAYOUT_AS_TEMPLATE = (
    "Saves a company's page as a new layout template.\n"
    "Hidden panels are left out. Returns the template and not_copied: panels showing figures only this company "
    "has, each with its reason. The company keeps its template.")
TEMPLATE_ID = "The template's id, as list_layout_templates gives it."
TEMPLATE_NAME = "The template's name, 1 to 60 characters."
TEMPLATE_COPY_OF = "The id of the template whose panels are copied; without it the new one is empty."
TEMPLATE_IS_DEFAULT = "True makes it the default template; the earlier default loses the mark."
TEMPLATE_PANELS = (
    "The panels to change, each with panel_id (from layout_template) and any of level (glance, trend or all_data), "
    "tab (a key of company_layout's tabs) and title. A null level or tab returns to the default. A panel that changes "
    "tab stands last unless order names it.")
TEMPLATE_ORDER = "Panel ids from first to last. Panels left out follow in their present order."
TEMPLATE_LIMIT = "The most templates to return, from 1 to 200."
TEMPLATE_OFFSET = "How many templates to skip before the first one returned."
SAVE_SECTION = (
    "Saves one research section of a company, replacing the one under that key, and checks it.\n"
    "Returns the status, passed or has_findings, and every finding with its rule, line and sentence. A table, a "
    "heading, too many words or an unstored figure is a finding. A line holding only [[panel:<id>]] shows "
    "a panel from company_layout.")
SAVE_JUDGMENT = (
    "Saves a judgment on one target of a company, replacing the one there, and checks its text.\n"
    "Needs at least one source the service can find. The text holds at most 80 words. Returns the status, passed "
    "or has_findings, and every finding.")
CONFIRM_JUDGMENT = (
    "Confirms that a judgment still holds, stamping it with the company's latest period.\n"
    "Its text, level and sources stay as they were, and confirming again changes nothing. Returns the judgment "
    "with confirmed_at.")
READ_RESEARCH = (
    "Lists every research item of a company, saved or not, with its state and whether it needs renewal.\n"
    "Returns the latest period, the items in the catalogue's order, at most limit, and more, how many follow. "
    "include_text adds each item's text, sources, findings and fields.")
READ_RESEARCH_ITEM = (
    "Shows one research item with its text, sources, findings and fields.\n"
    "Name it as read_research does. A catalogue item not yet saved answers as missing.")
SAVE_VERDICT = (
    "Saves a company's verdict from two judgments, replacing the earlier one, and checks its text.\n"
    "The service computes the conclusion. Refused unless the projection is settled and the body holds the ten "
    "questions. Returns the status, every finding and the conclusion.")
READ_VERDICT = (
    "Shows a company's verdict with the projected yearly returns of this moment.\n"
    "Returns its state, missing, passed or has_findings, the conclusion, both judgments, the body, findings, "
    "renewal, and whether the projection changed afterwards.")
BUSINESS_FUNDAMENTALS = "passes or fails, as the first five questions decide it."
VERDICT_MANAGEMENT = "passes or fails, as the last five questions decide it."
VERDICT_BODY = (
    "At most 900 words with no heading or table. Each of the ten questions opens a paragraph in bold, in their "
    "order, and a paragraph opening **Judgment:** follows the fifth and the tenth."
)
SECTION_KEY = "The section's key, such as business or calls/FY2026Q1; a refused key lists the allowed ones."
SECTION_BODY = "The section's whole prose, without tables or headings."
JUDGMENT_TARGET = (
    "What is judged: statement:<key>, such as statement:balance_sheet, line:<source>:<name>, such as "
    "line:line_item:revenue, panel:<id> or kpi:<name>."
)
JUDGMENT_LEVEL = "The judgment's level: fine, watch or concern."
JUDGMENT_TEXT = "The judgment in at most 80 words."
JUDGMENT_SOURCES = "What the judgment rests on, at least one."
SOURCE_KIND = "figure, document or table."
SOURCE_REF = (
    "For a figure <source>:<name>:<period type>, such as line_item:revenue:FY; for a document a saved "
    "document's path; for a table its name."
)
SOURCE_NOTE = "Where in it, such as note 7, long-term debt; may be empty."
INCLUDE_TEXT = "true to add each item's text, sources, findings and fields."
RESEARCH_LIMIT = "The most items to return, from 1 to 100."
RESEARCH_ITEM = "The item, written section:<key> or judgment:<target>."
LIST_DOCUMENTS = (
    "Lists a company's saved documents, newest period first.\n"
    "Use it to find a document's path. Returns documents, each with path, kind, period_end, url, saved_at and lines "
    "(null when its file is gone), and more, how many follow.")
SEARCH_DOCUMENTS = (
    "Finds a phrase in a company's saved documents, whatever its case and spacing.\n"
    "Use it to find where a filing or call mentions something. Returns passages, each with path, line, text and the "
    "lines before and after, and more, how many follow.")
READ_DOCUMENT = (
    "Reads a range of numbered lines of one saved document.\n"
    "Use it after list_documents or search_documents. Returns at most 200 lines and 30,000 characters, total_lines "
    "and left_out; while left_out is above zero, continue from to_line + 1.")
DOCUMENT_KIND = "Only documents of this kind, as list_documents names it; a refused kind lists the company's kinds."
DOCUMENT_LIMIT = "The most documents to return, from 1 to 200."
DOCUMENT_QUERY = "The literal phrase to find within one line, at least three characters; not a pattern."
SEARCHED_PATH = "Search only the document at this path, as list_documents names it."
PASSAGE_LIMIT = "The most passages to return, from 1 to 50."
DOCUMENT_PATH = "The document's path, as list_documents names it."
FROM_LINE = "The first line to return; lines are numbered from 1."
TO_LINE = "The last line to return; left empty, 199 lines after from_line."
SAVE_PROJECTION_TREE = (
    "Stores a company's projection tree, with values for its cases.\n"
    "The tree replaces the stored one and every valued case is recalculated. Returns the projection as "
    "read_projection does. A refused call stores nothing and lists every reason.")
SET_PROJECTION_VALUES = (
    "Changes values of one projection case and recalculates every valued case.\n"
    "A case's first call gives five years of every assumption; later calls may give one entry. Returns the "
    "projection as read_projection does. A refused call stores nothing and lists every reason.")
SET_PROJECTION_REASONING = (
    "Sets the lens, the rationale and the assumptions' bases of a company's projection.\n"
    "Parts left out stay as stored. A figure must be a stored one. Returns the projection as read_projection does. "
    "A refused call stores nothing and lists every reason.")
LENS = f"The lens the projection is argued through: one of {', '.join(LENSES)}."
RATIONALE = "Why this lens and these cases, at most 300 words of prose without tables or headings."
BASIS = (
    "An object from assumption name to the reason behind its values, at most 60 words each; assumptions left out "
    "keep theirs.")
BASIS_SCHEMA = {"anyOf": [{"type": "object", "additionalProperties": {"type": "string"}}, {"type": "null"}]}
SETTLE_PROJECTION = (
    "Marks a company's projection as settled by the owner.\n"
    "Every case needs values, and the projection a lens and a basis for every assumption. Returns the projection as "
    "read_projection does.")
READ_PROJECTION = (
    "Shows a company's projection: its tree, its three cases and its state.\n"
    "Returns the lens, rationale, base year, price, nodes with their bases, each case's values, five years, share "
    "price, yearly return and dividends, and warnings.")
READ_PROJECTION_TRACKING = (
    "Shows whether each assumption of a company's projection is on track against what it has reported.\n"
    "Returns the rule in words and, for each valued case, the count per status and each assumption's assumed "
    "and reported values.")
LIST_PROJECTIONS = (
    "Lists every company's projection with each case's yearly return, share price and status counts.\n"
    "Returns the rule, the matching companies and how many more there are.")
PROJECTION_QUERY = "Keeps companies whose ticker or name contains this; letter case is ignored."
FILTER_CASE = f"The case that status and min_return_pct read: one of {', '.join(PROJECTION_CASES)}; null means base."
FILTER_STATUS = (
    "Keeps companies with at least one assumption of this status in the case: ahead, on_track, behind or no_data.")
MINIMUM_RETURN = "Keeps companies whose yearly return in the case is at least this percent."
PROJECTION_LIMIT = "How many companies to return, from 1 to 200."
PROJECTION_OFFSET = "How many matching companies to skip."
PROJECTION_NODES = (
    f"The nodes of the tree, at most 60. It needs {', '.join(REQUIRED_NODES)}. A node with a formula over other "
    f"nodes is computed; one without is an assumption. Units: {', '.join(NODE_UNITS)}."
)
BASE_FISCAL_YEAR = (
    "The fiscal year the projection starts from; null keeps the stored one, or takes the latest year with "
    "annual revenue."
)
PROJECTION_CASE_VALUES = (
    f"Values for each case to set, keyed by {', '.join(PROJECTION_CASES)}; null keeps the stored values."
)
PROJECTION_ENTRIES = "The values to set, one entry for each assumption and fiscal year."
CHANGED_CASE = f"The case to change: one of {', '.join(PROJECTION_CASES)}."
_TEXT = {"type": "string"}
PROJECTION_NODES_SCHEMA = {
    "type": "array",
    "items": {
        "type": "object",
        "properties": {
            "name": {**_TEXT, "description": "Lower case letters, digits and underscores, such as revenue."},
            "label": _TEXT,
            "unit": {**_TEXT, "description": f"One of {', '.join(NODE_UNITS)}."},
            "formula": {**_TEXT, "description": "Arithmetic over node names, with prior(name) for the year before."},
            "reported": {
                "type": "object",
                "description": "The stored figure this node is tracked against, by its address.",
                "properties": {"source": _TEXT, "name": _TEXT, "period_type": _TEXT},
                "required": ["source", "name", "period_type"],
            },
            "better": {**_TEXT, "description": "higher or lower."},
            "base_value": {"type": "number", "description": "The base year's value when no reported figure gives one."},
        },
        "required": ["name", "label", "unit"],
    },
}
PROJECTION_ENTRIES_SCHEMA = {
    "type": "array",
    "items": {
        "type": "object",
        "properties": {"node": _TEXT, "fiscal_year": {"type": "integer"}, "value": {"type": "number"}},
        "required": ["node", "fiscal_year", "value"],
    },
}
PROJECTION_CASE_VALUES_SCHEMA = {
    "anyOf": [
        {"type": "object", "properties": {case: PROJECTION_ENTRIES_SCHEMA for case in PROJECTION_CASES},
         "additionalProperties": False},
        {"type": "null"},
    ],
}

START_RUN = (
    "Starts agent work on one company and answers at once with the queued run.\n"
    "A worker does the work; follow it with run and run_events. A refusal lists every reason.")
RUN = "Shows one run: its status, result, error, tokens used and estimated price."
LIST_RUNS = (
    "Lists runs of agent work, newest first.\n"
    "Returns the runs and how many more there are.")
LIST_RUN_KINDS = (
    "Lists the kinds of run that can be started, each with its default budget.\n"
    "Also returns the most any run may be given.")
RUN_EVENTS = (
    "Reads what a run did, as numbered events after a given number.\n"
    "Returns the events and how many more follow them.")
CANCEL_RUN = (
    "Cancels a queued or running run.\n"
    "A run that has ended is left as it is. An agent cannot call this.")
CONTINUE_RUN = (
    "Continues a failed, cancelled or budget-reached run.\n"
    "Only the steps not done run again. A run that ended at its budget needs budget_usd. An agent cannot call this.")
REPORT_FINDINGS = (
    "Records what a reviewer found on the step that calls it, replacing what the step reported before.\n"
    "Call it once, at the end of a review, also with an empty list when nothing is wrong. Only an agent inside a run "
    "can call it. Returns how many findings were recorded.")
STREAM_RUN_EVENTS = "Streams a run's events as server-sent events, and follows the run until it ends."
FINDINGS = "What is wrong, one sentence for each finding: at most 50, each of at most 500 characters."
READ_USAGE = (
    "Lists agent runs with the tokens and the estimated price of each, and totals per company and per kind of work.\n"
    "Totals cover every matching run, not only the page. A refusal lists every reason.")
USAGE_COMPANY_FILTER = "Keeps the runs and totals of this ticker."
USAGE_LIMIT = "How many runs to return, from 1 to 100."
RUN_ID = "The id of the run."
RUN_KIND = "The kind of run, such as single_agent; list_run_kinds names them."
RUN_REQUEST = (
    "What the kind needs. single_agent takes agent, input (what the agent is to do) and, to go on with an earlier "
    "conversation, conversation. close_gaps, read_kpis and verdict take {}. research takes {} or peers, a list of at most "
    "four tickers. judgment takes target: statement:<key>, line:<source>:<name>, panel:<id> or kpi:<name>."
)
RUN_BUDGET = "The most the run may spend, as an estimate in US dollars; null takes the kind's default."
RUN_FURTHER_BUDGET = (
    "The further amount the run may use, as an estimate in US dollars; null keeps the run's budget.")
RUN_COMPANY_FILTER = "Keeps the runs of this ticker."
RUN_KIND_FILTER = "Keeps the runs of this kind."
ACTIVE_RUNS = "Keeps only queued and running runs."
RUN_LIMIT = "How many runs to return, at most 100."
EVENTS_AFTER = "Returns the events numbered above this."
EVENT_LIMIT = "How many events to return, at most 500."
DEFINE_KPI = (
    "Defines a KPI to track for one company, replacing the one of that name; no value is stored.\n"
    "Use it for a number only this company reports. Returns the definition; a refusal lists every reason. Unit and "
    "period type cannot change once values exist.")
RECORD_KPI_VALUE = (
    "Records a KPI's value for one period, only if the quoted passage of a saved document holds that number.\n"
    "Use it after define_kpi; recording a period again replaces it. Returns the period, value and origin, or why "
    "nothing was stored.")
READ_KPIS_BY_RULE = (
    "Reads a company's waiting KPIs from the same table row as their last value, with no agent.\n"
    "Use it before recording values yourself. Stores each verified value and says why every other KPI was left. "
    "Asking again changes nothing.")
LIST_KPIS = (
    "Lists a company's KPIs, each with its latest value and the period still waiting to be read.\n"
    "Use it to see what is tracked. Returns each definition, its count of values, and how many more KPIs follow.")
KPI_NAME = "The KPI's name: lower-case letters, digits and underscores, such as stores_opened."
KPI_LABEL = "The name a reader sees, such as Stores opened."
KPI_MEANING = "One sentence of at most 40 words that says what the KPI counts."
KPI_UNIT = "USD, USD per share, percent or count."
KPI_PERIOD_TYPE = "FY for a figure reported each fiscal year, Q for one reported each quarter."
KPI_WHERE_REPORTED = (
    "The kind of document that reports it: press_release, annual_report_business, "
    "annual_report_management_discussion, annual_report_notes or web.")
KPI_PERIOD = "The period the value covers, written FY2026 for an annual KPI or FY2026 Q4 for a quarterly one."
KPI_NUMBER = "The number as the passage writes it, such as 1,234 or (5.2)."
KPI_SCALE = "units, thousands, millions or billions."
KPI_DOCUMENT = "The saved document's path, as list_documents gives it."
KPI_PASSAGE = "The words of the document that hold the number, quoted exactly."
KPI_SCALE_PASSAGE = "The words that state the scale, such as (in millions), when the passage itself does not."
KPI_LIMIT = "How many KPIs to return, from 1 to 200."
KPI_OFFSET = "How many KPIs to skip before the first one returned."
SEND_MESSAGE = (
    "Sends the owner's question or follow-up about a company and answers at once with the run that writes the reply.\n"
    "Read the reply with thread. Refused while another reply is being written; a refusal lists every reason.")
RETRY_MESSAGE = (
    "Sends a message again whose reply failed, was cancelled or reached its budget.\n"
    "It keeps its place in its group and answers at once with the run. A refusal lists every reason.")
THREAD = (
    "Shows a company's questions, latest activity first, each with its replies, its follow-ups and their state.\n"
    "working names the reply being written; more counts the further questions.")
MESSAGE_TEXT = "The question or request in the owner's words, at most 4000 characters."
FOLLOW_UP_TO = "The id of any message of the company that this one follows up on; null asks a new question."
MESSAGE_ID = "The id of the message, as thread gives it."
THREAD_SEARCH = "Keeps the questions in which any message or reply holds this text, whatever its case and spacing."
THREAD_LIMIT = "How many questions to return, from 1 to 50."
THREAD_OFFSET = "How many questions to skip before the first one returned."

PREVIEW_QUARTER_UPDATE = (
    "Shows what a quarter update would renew for a company, with its budget, and changes nothing.\n"
    "When no update is offered, reason says why. Items renewed by the annual report are only counted.")
