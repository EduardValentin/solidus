# Collecting and serving figures

Read it before changing collection, loading, fiscal years, breakdowns, tables, cited figures or saved documents.

## The data service

The data service collects the SEC filings, share prices and documents of US-listed companies into one Postgres database that holds every company, and builds the tables of figures a report shows. It lives in `service/` and runs in Docker (see [runtime](runtime.md)). A peer is a company like any other, linked to the company it is a peer of by a row of `peer_link`.

## Collecting

The tools are listed in [`AGENTS.md`](../AGENTS.md#tools).

The collecting tools return a receipt: what was collected, what is missing, and which checks failed. They never return the data itself. Read the data back with `read_data`.

A first collection normally ends `complete_with_gaps`: some line items have no source yet, and some balance-sheet lines are not yet assigned to a line item. Close those gaps by reading the statement as filed with `read_statement_as_filed` and proposing mappings with `propose_mapping`.

Every line item has one of five statuses: `resolved`, `computed`, `unmapped`, `mismatch` or `not_reported`. A line that is `not_reported` has an empty value, because the company has no such line. The service sets it for a balance-sheet line once every balance-sheet line with an amount is assigned to a line item. For an income-statement or cash-flow line, only a `declare_not_reported` call sets it, and the declaration is applied again on every later collection, only to years where the service found no source. A declaration never hides a figure. Declarations are stored in the `declarations` table.

## Loading and refreshing a company

`request_load` stores the company and answers at once with a job; the worker collects its statements, its documents and insider transactions, and the full available daily closing price history and its share splits, with no agent. The latest quote stays in `price`. Each successful price collection replaces `price_history` with the daily series, price returns from prior closes, closing extremes over 52 weeks and trailing averages of 20, 50 and 200 sessions. Refresh older companies to fill this history. Read the job with `job` until its status is `done` or `failed`; a failed job says why in `error`, and asking again completes it. A company with no annual report on form 10-K is refused. A bank or an insurer loads with a warning that its statements do not fit the standard rows.

A company is loaded once a load has ended. `open_company` shows its status: its gaps (`gaps.groups`: line items with no source, line items that differ from the filed statement, and revenue breakdowns with neither a saved breakdown nor a declaration that there is none, each group with its sentence and its entries, and each entry with the fiscal years of that problem; the sentences are also the company's `attention` sentences once a line item has a gap), `proposal_refusal`, the jobs waiting for it and the age of its data, and it queues a refresh when the data is more than seven days old. A load and a refresh apply the stored mappings, declarations and breakdowns, and save the breakdowns the filed rows settle. Neither a load nor a refresh starts an agent.

One worker runs. When it starts, it fails every job a restart interrupted, with "interrupted by a restart".

Only `long_term_debt`, `current_debt` and `short_term_investments` are counted as zero inside a metric, and only when their status is `not_reported`. The `inputs_not_reported` column of the `metrics` table names the inputs that were counted as zero.

Fiscal years are named the way the company names them, taken from what its annual reports state to the SEC. A share count that has been restated for a share split has the status `computed`, and its detail says so.

A fiscal year is a period of a year's length (52 or 53 weeks included) that the annual reports present, whatever day it ends on. When its ends stop being whole years apart, the company moved its year end; nothing names a company. Every full year on both sides is kept under its own name. The days between the last old year and the first new one are the transition period: a row of the `year_end_changes` table (`read_data`) and a sentence in `year_end_changes` of `open_company`, in the notes of the annual tables and in the panels that show it. Across a change:

- Annual growth, compound growth and the headline's comparison have no figure. Nothing compares two years that are not whole years apart.
- A quarter is compared with the quarter that ended a year earlier, whatever its number: such as `FY2023 Q1` with `FY2021 Q2`. When none did, it is compared with the fourth quarter before if the quarters between them follow on, else there is no comparison, and the quarter's table says so. Quarters of the transition period are in no fiscal year and are not stored.
- A trailing twelve months adds four quarters only when they follow on from each other by date. Otherwise it is the last fiscal year plus the year to date, minus the same months a year earlier when those were not restated since, or empty with the reason.
- A projection made before the change answers `no_data` for the years after it, with the reason.

A refresh reads the older annual reports, so it applies this to a company loaded earlier.

The schema is the migrations under `service/src/solidus/storage/migrations/`; `make up` applies the pending ones. One writing call at a time may hold a company; a second waits about thirty seconds, then is refused with "another operation is writing to this database; try again shortly". Calls for different companies run side by side. A read never waits for a writer.

## Tables and cited figures

The service builds each table from the database: the ten-year statements, returns, growth, cash spent, quarterly results, insider transactions, a company beside its peers, the latest statements as the company presents them and revenue by segment, region, product or channel. Amounts are in millions of US dollars, share counts in millions to one decimal, per-share figures in dollars to the cent and percentages to one decimal. A line the company does not report reads `not reported`, an unresolved line reads `—`, and no table shows a tag name.

The revenue tables need a breakdown. Every collection saves one for each name with no saved breakdown whose axis settles it: `segments` the business segments axis, `regions` the geographical axis, `products` the product or service axis, `channels` the sales channel axis. The members are all the rows of the latest annual report that carry only that axis, at least two with different labels, and they must add up to revenue; the range starts where the unbroken run of years that add up starts. A saved breakdown is never touched by this.

For a name still listed as a gap, or to replace one, read the `segments` rows of the latest annual report with `read_data`, and propose the members with `propose_breakdown`: each member's tags are the second entries of one row's `dimensions`. The service saves it only when the members add up to the company's revenue, and applies it again on every later collection. A later year that stops adding up gets no figures and a failed check. When a company reports no breakdown of a kind, close the gap with `declare_no_breakdown`. It is refused when a breakdown of the name is saved or the filed rows settle one. The declaration is kept across loads and refreshes, is listed by `read_data` as `no_breakdown_declarations`, and has no effect once a breakdown of the name is saved.

The rules below for writing a figure are what the check of a saved section or judgment applies. A figure the text cites must equal, once rounded to the precision written, a figure the company has by its address, a figure of a built table, or a figure recorded with `record_text_figure`. A number written with a currency sign, a percent sign, a scale such as million or billion, or per share is a figure; a number written with none of those marks is not checked, so every amount in a sentence carries its own unit.

- Write the scale with every amount: `$46.4 billion`. A number never takes its scale from a neighbour, so write `$1.5 billion to $2.0 billion`, never `$1.5 to $2.0 billion`.
- Write per-share amounts to the cent: `$2.10 per share`. A dollar amount with no scale counts as a per-share figure only when it is written to the cent in a sentence about per-share amounts.
- A figure is read across a wrapped line: a number at the end of a line takes its percent sign or scale from the start of the next.
- State the two figures, never a difference or ratio you calculated from them.

## Documents

The service saves documents under the documents directory (`.raw/documents` unless `RESEARCH_DOCUMENTS_DIR` says otherwise, gitignored), and a document's path starts with its ticker. The `documents` table keeps the page's address and the time it was saved for a web page.

`save_web_document` fetches a page or PDF that the company itself published, such as a call transcript or a results presentation, and saves its text under `<TICKER>/web/`. A figure recorded from such a document with `record_text_figure` keeps only a fingerprint of its passage, never the words, so the database holds none of a third party's text. The figure can be traced again by fetching the page again and finding the passage with the same fingerprint, while the page stays published and unchanged; the service does not do this by itself.

A request to any site other than the SEC sends the user agent `research-data`, never `SR_SEC_USER_AGENT`. The SEC refuses that user agent, so SEC filings are saved with `collect_documents`, not `save_web_document`.

An agent with no file system reads the saved documents with `list_documents`, `search_documents` and `read_document`. They read only a path the `documents` table lists for the named company, inside that company's folder, and write nothing. A search finds a literal phrase within one line, at least three characters, and returns at most 50 passages. A read returns at most 200 lines and 30,000 characters, cuts and marks a line over 4,000 characters, and counts in `left_out` the lines it kept back, so the next call starts at `to_line + 1`.

## From a browser or `curl`

The same operations are available over HTTP, all under `/api`. With `APP_BASE_PATH` set, as on TEST, every path here and `/mcp` and `/docs` start with it:

```bash
make up
curl http://localhost:8321/api/health
make down
```

The port here and below is the default; `make status` prints this checkout's address.

The routes are in the tool table of [`AGENTS.md`](../AGENTS.md#tools); the health check is `GET /api/health`, and `GET /api/runs/{run_id}/events/stream` has no tool.

While it runs, `http://localhost:8321/docs` lists every operation. The local stack answers only on this machine, and it has no authentication: anything running on this machine can use it.
