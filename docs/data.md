# Collecting and serving figures

Read it before changing collection, loading, fiscal years, breakdowns, tables, cited figures or saved documents.

## The data service

The data service collects the SEC filings, share prices and documents of US-listed companies into one Postgres database that holds every company, and builds the tables of figures a report shows. It lives in `service/` and runs in Docker (see [runtime](runtime.md)). A peer is a company like any other, linked to the company it is a peer of by a row of `peer_link`.

## Collecting

The tools are listed in [the developer guide](development.md#tools).

The collecting tools return a receipt: what was collected, what is missing, and which checks failed. They never return the data itself. Read the data back with `read_data`.

A first collection normally ends `complete_with_gaps`: some line items have no source yet, and some balance-sheet lines are not yet assigned to a line item. Close those gaps by reading the statement as filed with `read_statement_as_filed` and proposing mappings with `propose_mapping`.

### Company rules and shared examples

The ticker-scoped `mappings` and `breakdowns` tables are the company rule registry. Each row keeps its fiscal range and source. A ticker that changes SEC issuer cannot inherit the prior issuer's data. Collection reads company corrections and shared examples into separate types. Only company corrections can be saved through the proposal tools.

`propose_mapping` and `propose_breakdown` default to `company_only=true`. Existing rows migrate as company-only. A caller can offer a standard example with `company_only=false`. The service still checks eligibility. A private rule using a standard tag stays private. Shared examples never contain company rules, dates, amounts, citations or formulas.

On the first collection of a new annual filing, the service tries the preceding year's successful bounded rules for remaining gaps. Every input needs the same filed tag, caption, unit, sign and total status. Note sources stay annual. The same proposal checks apply to the new figures. Revenue members must keep their dimensions and reconcile to current revenue. A successful match saves a separate company-only row for the new year. A mapping records its origin as `company_rule` or `company_note`. The original date range stays intact. A historical correction cannot overwrite an existing current selection. Refresh, quarterly updates and Close gaps all use this collection path.

### Reusable annual rules

The service tries a company's saved mapping for the year first. Otherwise it tries standard tags and filed alternatives from `kernel/line_items.py`. A label can require a particular tag, a calculation parent and no competing line. A source must fit the statement and period. Check failures and ambiguous matches stay visible.

For selected balance items the service also checks the annual filing’s detailed note tables. It requires a consolidated year-end amount, the right currency and label, and agreement with SEC company facts for standard tags. Look for `statement=note` in `filed_statement` to see the candidate rows. The resolved line names the note. An ambiguous note stays open even when the primary balance sheet is fully assigned.

A qualified label such as an acquisition subtotal needs corroboration from the inline filing. The visible caption must describe the full line and match the tag, period, unit and scaled amount. Competing lines still block it. Separate components of current debt can be added when their signed calculation reconciles to current liabilities.

An accepted `propose_mapping` stays with its company. It can supply an example for other companies only when the direct tag uses a standard namespace (`us-gaap`, `srt` or `dei`) and the filed caption matches the permitted pattern for that line. The service reads examples from active direct mappings with a matching resolved annual value and filed row. It compares the entire tag. Issuer extensions never enter shared examples, even when two companies use the same local name. The target needs its own matching row, label, unit, presentation sign and total flag, a permitted meaning for the line item, and agreement with its annual data. It rejects competing claims and failed identities. A note example can match only a note. An accepted note mapping retains its source type in the mapping origin. A change to a statement source requires a fresh proposal. The same service verifies direct note proposals from Close gaps and rechecks them on each refresh. Reuse fills only an unmapped year. It writes no mapping to the target, so a withdrawn example stops qualifying on refresh. Amounts, formulas, dates and declarations always stay local.

When the consolidated tag is missing, a rule can sum dimensional members for intangible assets or acquisitions. The sum must reconcile with the filing's signed calculation, including every sibling and the consolidated parent. The service can also compute gross profit, combined selling and administrative expenses or total liabilities from checked statement lines. Liabilities need an independent sum of classified components. A current portion of long-term debt in the notes must reconcile with noncurrent debt and the total in one filing. Annual evidence alone does not establish a quarterly source.

Every line item is `resolved`, `computed`, `unmapped`, `mismatch`, `not_disclosed` or `not_reported`. The detail records the reason. A line marked `not_reported` has no value. Full balance-sheet coverage can establish absence. A reconciled set of classified current assets can settle inventory or short-term investments independently. When selling and administrative expenses appear together with no separate lines, the components remain empty. Dividend payments can be marked absent when the signed financing total reconciles entirely to known non-dividend flows. The separate `declare_not_reported` operation remains available for income and cash-flow declarations. The service reapplies declarations from the `declarations` table only where it found no source.

### Finding sources for open gaps

`read_gap_sources` reads stored data for one company. Each statement group (`income`, `balance`, `cash_flow`) returns unassigned rows across unresolved years, grouped by tag, label, unit and total status. Balance results include relevant note candidates. The first page lists missing statements and report paths. The `breakdowns` group returns annual revenue members for the latest year using the same period and tag selection as automatic collection. The `not_separately_disclosed` list distinguishes known absences from outstanding gaps. An unavailable source cannot establish absence.

Follow `next_offset` until it is null before proposing changes. Use `read_statement_as_filed` for context on a particular year. The index offers candidates only. The existing proposal and citation operations validate every write.

### Annual report evidence

Close gaps prepares searchable `annual_report_full` documents for years with unmapped lines. The collector tries structured sources first. For a remaining annual USD line it can call `resolve_gap` with an exact passage from that fiscal year's 10-K. The agent judges meaning, scope and period. The service checks the filing, passage, quoted number and scale, conflicting sources and accounting identities. Missing or ambiguous evidence leaves the gap open.

A reported amount or an explicit zero becomes a resolved annual value. A line explicitly combined with another amount becomes `not_disclosed` and stays empty in calculations. The company dialog shows the source passage, scale heading and accession. Each refresh checks the document fingerprint and the original and latest filing accessions. A change requires fresh evidence. Structured sources take priority. A citation never creates a mapping, a quarterly source or a rule for another company.

### Extending a rule

For a new direct source, put the standard tags, permitted filed alternatives and optional example label together on the line item. Use a required calculation parent and competing labels where a smaller row could be mistaken for the whole. A complete signed calculation that contradicts a candidate blocks reuse. For a direct source a later annual report can confirm the same tag, caption and amount with a fully reconciled calculation for that period. When facts repeat, use the most precise compatible value and leave conflicting amounts unresolved. An annual source that depends on the filing stays annual.

Use `NoteRule` for eligible year-end note captions and `example_label` to permit agent examples. Use `qualified_label` for captions that require an inline check and `additive_parts` for disjoint sibling tags with an independently reported parent. Avoid issuer names and amounts in rules.

For a new subtotal, register its two inputs, sign and eligibility check together in `figures/statement_totals.py`. A reported total needing review blocks the fallback. For a dimensional sum, add the concept, axis and independent parent to `figures/dimensional.py`. Exercise both a matching filing and a counterexample, then [compare collection results](operations.md#comparing-collection-rules) on unchanged filings.

## Loading and refreshing a company

`request_load` stores the company and answers at once with a job; the worker collects its statements, its documents and insider transactions, and the full available daily closing price history and its share splits, with no agent. The latest quote stays in `price`. Each successful price collection replaces `price_history` with the daily series, price returns from prior closes, closing extremes over 52 weeks and trailing averages of 20, 50 and 200 sessions. Refresh older companies to fill this history. Read the job with `job` until its status is `done` or `failed`; a failed job says why in `error`, and asking again completes it. A company with no annual report on form 10-K is refused. A bank or an insurer loads with a warning that its statements do not fit the standard rows.

A company is loaded once a load has ended. `open_company` groups gaps by missing source, source outside the expected statement, conflicting value and missing revenue breakdown. The entries list affected fiscal years, with current gaps first and a count of missing latest-year metrics that use the input. It also shows `proposal_refusal`, pending jobs and data age, and queues a refresh after seven days. Loads and refreshes reapply collection rules, saved mappings, declarations and breakdowns without starting an agent.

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

Collection tries the standard business segment, geography, product or service, and sales channel axes. It tries the axis alone, then a unique group with other recognized axes held fixed. For products it can replace a segment with its explicitly linked products and keep the remaining segments. The segments must reconcile to revenue and each product group to its own segment. Ambiguous or incomplete groups stay open.

A previous selection can disambiguate overlapping totals. Only selections made entirely of standard `us-gaap`, `srt` or `country` member tags qualify. The shared example contains the breakdown kind and tag sets alone. The target supplies its own rows, labels, amounts and year range. Automatic collection starts with the unbroken run of matching years through the latest year.

For an open gap, read `read_gap_sources` and send disjoint members to `propose_breakdown`. Use the second entry of every dimension on each selected row. A local selection needs at least two nonzero components, no conflicts and a sum that reconciles to revenue in each covered year. A failed year gets no figures and a failed check. Historical figures do not close a current gap.

A verified annual revenue total alone, or a single category equal to it, does not create a split. The service records absence in `no_breakdown_declarations` and rechecks the filing on refresh. Use `declare_no_breakdown` for another missing kind only with complete evidence. Missing filings, unknown revenue dimensions and partial splits cannot establish absence. A new disclosure supersedes an earlier declaration.

The rules below for writing a figure are what the check of a saved section or judgment applies. A figure the text cites must equal, once rounded to the precision written, a figure the company has by its address, a figure of a built table, or a figure recorded with `record_text_figure`. A number written with a currency sign, a percent sign, a scale such as million or billion, or per share is a figure; a number written with none of those marks is not checked, so every amount in a sentence carries its own unit.

- Write the scale with every amount: `$46.4 billion`. A number never takes its scale from a neighbour, so write `$1.5 billion to $2.0 billion`, never `$1.5 to $2.0 billion`.
- Write per-share amounts to the cent: `$2.10 per share`. A dollar amount with no scale counts as a per-share figure only when it is written to the cent in a sentence about per-share amounts.
- A figure is read across a wrapped line: a number at the end of a line takes its percent sign or scale from the start of the next.
- State the two figures, never a difference or ratio you calculated from them.

## Documents

The service saves documents under the documents directory (`.raw/documents` unless `RESEARCH_DOCUMENTS_DIR` says otherwise, gitignored), and a document's path starts with its ticker. The `documents` table keeps the page's address and the time it was saved for a web page.

`save_web_document` fetches a page or PDF that the company itself published, such as a call transcript or a results presentation, and saves its text under `<TICKER>/web/`. A figure recorded from such a document with `record_text_figure` keeps only a fingerprint of its passage, never the words, so the database holds none of a third party's text. The figure can be traced again by fetching the page again and finding the passage with the same fingerprint, while the page stays published and unchanged; the service does not do this by itself.

A request to any site other than the SEC sends the user agent `research-data`, never `SR_SEC_USER_AGENT`. The SEC refuses that user agent, so SEC filings are saved with `collect_documents`, not `save_web_document`.

The browser reads a listed source through `GET /api/companies/{ticker}/documents/view?path=…`. The service looks up the filing by accession and uses its primary file or the matching exhibit in the SEC index. It returns isolated HTML with section anchors and the fiscal year matching the stored period end. The statement API includes each row’s signed `presented_value`. For a saved web source, the service fetches the published file again and returns it inline if its bytes identify a PDF. The published file may have changed since collection. The saved text stays unchanged.

An agent with no file system reads the saved documents with `list_documents`, `search_documents` and `read_document`. They read only a path the `documents` table lists for the named company, inside that company's folder, and write nothing. A search finds a literal phrase within one line, at least three characters, and returns at most 50 passages. A read returns at most 200 lines and 30,000 characters, cuts and marks a line over 4,000 characters, and counts in `left_out` the lines it kept back, so the next call starts at `to_line + 1`.

## From a browser or `curl`

The same operations are available over HTTP, all under `/api`. With `APP_BASE_PATH` set, as on TEST, every path here and `/mcp` and `/docs` start with it:

```bash
make up
curl http://localhost:8321/api/health
make down
```

The port here and below is the default; `make status` prints this checkout's address.

The routes are in the tool table of [the developer guide](development.md#tools); the health check is `GET /api/health`, and `GET /api/runs/{run_id}/events/stream` has no tool.

While it runs, `http://localhost:8321/docs` lists every operation. The local stack answers only on this machine, and it has no authentication: anything running on this machine can use it.
