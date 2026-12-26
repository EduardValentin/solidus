# Solidus

A web app and a data service for factual research on US-listed companies: the service keeps a database of each company's figures and saved documents, agents write and check research from it, and a company's returns are projected and judged. It is a personal project.

This file owns paths, runtime, layout, allowed writes and maintenance. The `stock-research` skill starts and follows research, and the agents of `service/agents/` do it, with `service/agents/shared/` owning what each section and judgment holds. The `stock-verdict` skill starts and follows the proposing run and the verdict run and passes the owner's messages on; `service/agents/shared/` owns the lenses, the settling rules and the verdict's questions.

## Layout

| Path | Contents |
|---|---|
| `.agents/skills/<skill>/` | Skill sources: `stock-research` (starts and follows research through the service), `stock-verdict` (takes a researched company to its settled projection and verdict through the service) and `explaining-financial-concepts` |
| `.claude/skills/<skill>` | Relative symlink to each skill source — never replace one with a second copy |
| `service/agents/` | The agents the service runs, one file each: front matter naming its tools, tier, effort and web search, then its instructions. A line `@include shared/<file>.md` is replaced by that file of `shared/` |
| `service/` | The data service: source and tests — see "Data service" |
| `web/` | The app's frontend: `src/app/` (shell and routes), `src/api/` (the generated types and the hooks), `src/ui/` (tokens, font and primitives), `src/features/` (one folder per feature, such as `runs`, `thread`, `explanations`, `projection` and `quarter-update`), `src/panels/` (one folder per panel type, the frame and the registry), `src/pages/` (one folder per page: the home list, the company page, the arranging of it, the research page, the questions page, one company's projection, the list of projections, the Runs page and the usage page), `e2e/` (the browser paths), `scripts/` (the API types) — see "Frontend" |
| `designs/` | The approved look: `visual-spec.md` holds every visual value and behaviour |
| `Dockerfile`, `.dockerignore` | The one image of the service and its frontend, built from the repository root; `.dockerignore` lets in only what the `Dockerfile` copies |
| `deploy/`, `.github/` | The deploy to the TEST VM and the CI workflow that runs it — see "Deploying to TEST" |
| `service/src/solidus/storage/migrations/` | The schema of the one Postgres database |
| `service/src/solidus/runs/`, `service/src/solidus/agent_runtimes/` | Agent runs: the ports and use cases of a run; the Claude runtime adapter and the reader of agent definitions — see "Agent runs" |
| `service/src/solidus/jobs/`, `service/src/solidus/companies/`, `service/src/solidus/interfaces/worker/` | The job queue and the working of jobs; the company operations (search, load, refresh, status, favourites, peers); the worker's loop |
| `service/src/solidus/run_plans/ports/` | The contract between a plan and the engine: a run's steps and what a plan answers |
| `service/src/solidus/run_plans/plans/` | The plan of each kind of run, one file each: `single_agent`, `close_gaps`, `read_kpis`, `research`, `judgment`, `propose_projection`, `verdict`, `quarter_update`; `review_steps`, the review rounds a plan reuses. A new kind is added to `build_run_plans` in `app/runtime.py` |
| `service/src/solidus/run_plans/engine/` | The engine that works a run from the plan of its kind: its agent tasks, steps side by side, the shared budget and cancelling |
| `service/src/solidus/threads/` | The owner's questions about a company: the stored messages, the three operations that send, send again and read them, and the reply's input — see "Questions" |
| `service/src/solidus/figure_addresses/` | The figure addresses: the resolver, its four sources and the two figure operations |
| `service/src/solidus/kpis/` | The company-specific KPIs: definitions, values stored only after the quoted-figure check, their figure source and sign source, the reading of a KPI by rule, and the four KPI operations |
| `service/src/solidus/explanations/` | The explanations: the stored entries, and the two operations that explain a figure and list the entries |
| `service/src/solidus/panels/` | The panels of a company's page: stored descriptions, their validation, data and layouts, the layout templates and the seeded one, `Standard`, and the thirteen panel and template operations |
| `service/src/solidus/research_items/` | Research items: the catalogue of sections and judgments, the checks on save, and the five research operations. Also the three operations that list, search and read a company's saved documents |
| `service/src/solidus/projections/` | The stored projections: saving a tree, setting and settling its values, its lens and reasons, the problems of a proposal, reading it, tracking it and listing all of them, its figure source and its company sign |
| `service/src/solidus/quarter_updates/` | What a new quarter lets the owner renew, and the operation that previews it; its functions are handed over by `app/runtime.py` |
| `Makefile` | Every local command; `make` lists them |
| `tools/` | `worktree_settings.py` and `load_company.py`, behind `make setup` and `make load`; `check_set/`, run by hand — see "Maintenance" |
| `compose.yaml`, `.mcp.json` | How Docker runs Postgres, the migrations and the data service, and where Claude Code reaches the tool server |
| `.env.example` | The settings to copy into `.env` |
| `.raw/sec/` | Gitignored cache of SEC responses, written by the data service |
| `.raw/documents/<TICKER>/` | Gitignored text of the documents the data service saved for a company; pages saved from the web are in its `web/` subfolder |
| `docs/architecture/` | The architecture rules of the service |

## Allowed writes

The data service writes the Postgres database, `.raw/documents/<TICKER>/` and `.raw/sec/`. The last two are gitignored.

Maintenance may also write `.agents/skills/`, the `.claude/skills/` symlinks, `service/`, `web/`, `designs/`, `docs/`, `tools/`, `deploy/`, `.github/`, `Dockerfile`, `.dockerignore`, `.gitignore`, `AGENTS.md`, `CLAUDE.md`, `README.md`, `Makefile`, `compose.yaml`, `.mcp.json` and `.env.example`.

Never write to other repositories, global Git config, or any path outside this checkout.

## Runtime

Using the tools needs neither Docker nor `.env` when they run on the TEST server. Running the service or its tests on this machine needs Docker, and `.env` at the repository root. In the main checkout, copy `.env.example` to `.env`; in a worktree, `make setup` writes it. Set `SR_SEC_USER_AGENT` to your name and email; the service sends it to the SEC with every request, as the SEC requires, and to no one else. `.env` is gitignored and must never be committed; a real environment variable of the same name overrides it.

| Setting | Meaning |
|---|---|
| `SR_SEC_USER_AGENT` | Required. Your name and email, sent to the SEC |
| `SR_YEARS_OF_HISTORY` | Optional, default `10` |
| `RESEARCH_DATABASE_URL` | The Postgres database. Compose sets it; set it yourself only to run the service outside Docker, where `api`, `worker` and `migrate` refuse to start without it |
| `RESEARCH_DOCUMENTS_DIR` | Where saved documents go, default `.raw/documents` |
| `RESEARCH_SEC_CACHE_DIR` | Where SEC responses are cached, default `.raw/sec` |
| `RESEARCH_FRONTEND_DIR` | The built frontend the API serves. Unset, it serves none. The image sets its copy, so neither compose file sets it |
| `APP_BASE_PATH` | The path every route, the tools and the documentation answer under, such as `/investing-research`. Default empty |
| `RESEARCH_ALLOWED_HOSTS` | Host names answered besides `localhost` and `127.0.0.1`, separated by commas. Any other host is answered 400 |
| `RESEARCH_AGENT_AUTH` | `subscription` (default) or `api_key`. With `subscription`, `api` and `worker` refuse to start when the Anthropic API key is set, because it would be billed |
| `CLAUDE_CODE_OAUTH_TOKEN` | Required by the worker with `subscription`, which refuses to start without it. The token `claude setup-token` creates; it lasts one year |
| `COMPOSE_PROJECT_NAME` | Names the stack's containers and database volume, default the folder name |
| `RESEARCH_IMAGE_TAG` | Tag of the built image, default `local` |
| `RESEARCH_API_PORT` | Host port of the API, default `8321` |
| `RESEARCH_POSTGRES_PORT` | Host port of Postgres, default `5432` |
| `RESEARCH_TEST_DATABASE_URL` | The database the Postgres and live suites empty; its name must contain `test`. Default `research_test` on the Postgres port |
| `RESEARCH_AGENT_RUNTIME` | What runs agents; default and only value `claude_sdk` |
| `RESEARCH_AGENT_MODEL_SMALL`, `_MEDIUM`, `_LARGE` | The model of each tier; defaults `haiku`, `sonnet`, `opus`, each the newest model of that family the agent runtime knows. Set an exact model id to hold a tier on it |
| `RESEARCH_RUN_BUDGET_USD` | The most any run may be given, default `50` |
| `RESEARCH_PARALLEL_STEPS` | How many steps of a run may work at once, default `3`; `deploy/` sets `1` |
| `RESEARCH_RUN_ID_HEADER` | The header a run's tool calls carry, default `X-Research-Run` |
| `RESEARCH_TOOLS_URL` | Where an agent reaches the tools, default `http://127.0.0.1:8321/mcp`; both compose files set it |
| `RESEARCH_AGENTS_DIR` | The agent definitions, default `service/agents`; the image sets its copy |
| `RESEARCH_AGENT_STATE_DIR` | The agent runtime's sessions, default `.raw/agent-state`; both compose files set it |

`compose.yaml` passes neither `APP_BASE_PATH` nor `RESEARCH_AGENT_AUTH`, so the local stack runs with their defaults, and of the agent settings only the token, the tools address and the state folder.

`make setup` writes the five settings from `COMPOSE_PROJECT_NAME` to `RESEARCH_TEST_DATABASE_URL` in a worktree. A main checkout leaves them unset.

The image is `investing-research-platform:local` unless `RESEARCH_IMAGE_TAG` says otherwise. `make up` builds it and starts Postgres, applies the migrations, serves on `127.0.0.1:8321` (or `RESEARCH_API_PORT`) and starts the worker, which takes the load and refresh jobs and the agent runs, and needs `CLAUDE_CODE_OAUTH_TOKEN` in `.env`. Run it again after any change under `service/` or `web/`, to the `Dockerfile` or to `compose.yaml`. `make down` stops the stack and keeps the database; `docker compose down -v` discards the database.

The process that serves the JSON API also serves the tools, at `/mcp` over streamable HTTP. `.mcp.json` names that endpoint on the TEST server, `https://${RESEARCH_TEST_HOST}/investing-research/mcp`, so a session reads and writes the server's data, the same the app shows, and starts nothing on this machine. Set `RESEARCH_TEST_HOST` to the server's host name in the shell that starts Claude Code, not in `.env`, which Claude Code does not read; without it the `research-data` server does not connect. Docker is not needed on the laptop to use the tools. The laptop must be on the tailnet, and be one of the owner's devices that the server admits (see "Deploying to TEST"). The first time Claude Code sees `.mcp.json`, and again when the file changes, it asks once to approve the `research-data` server.

### Working against the local stack

Start the stack with `make up`, add an entry of the same name in local scope, and start a new session:

```bash
claude mcp add --scope local --transport http research-data http://localhost:8321/mcp
```

Claude Code prefers that entry to the one in `.mcp.json`, and keeps it outside the repository. It holds for every checkout and worktree of this clone until you remove it, which returns new sessions to the server:

```bash
claude mcp remove --scope local research-data
```

In a worktree, use the port `make status` prints in place of `8321`.

## Running research

`/stock-research` and `/stock-verdict` are thin clients of the service: they start the work, relay it and write nothing themselves.

| To | Do |
|---|---|
| Research a company, or update its research | `/stock-research NKE`, or `/stock-research NKE against LULU and DECK` to name the peers. A company with no research, or an explicit request for a full new run, calls `start_run` with kind `research`; a researched one gets `preview_quarter_update` and, when an update is offered, a `quarter_update` run with everything selected. It follows the run with `run` |
| Judge a researched company | `/stock-verdict NKE` (see "The verdict") |
| Ask a question | Ask about a company. It calls `send_message` and reads the reply with `thread` |
| Settle a projection | Ask in the same way: the reply changes or settles it on the owner's word (see "Stored projections") |
| Stop or continue a run | It calls `cancel_run` or `continue_run` |

A run of kind `research` saves the company's sections and its nine standard judgments as research items; a run of kind `judgment` saves one (see "Agent runs"). A research agent can also be run alone, as a `single_agent` run.

### The verdict

`/stock-verdict NKE` needs a researched company; for one that is not loaded or not researched it prints one line that says how to fix it, and starts nothing.

1. With no projection, or when the owner asks for a new one, it runs `propose_projection` and prints each step, then the lens, the rationale, each case's yearly return and the warnings.
2. The owner settles the projection in the company's history: the skill sends their words unchanged with `send_message`, the later messages as follow-ups of the first, and prints each reply. It changes and settles nothing itself.
3. Once the projection is `settled` it runs `verdict` and prints the conclusion, the two judgments, the three returns and the findings left.

The verdict concludes `investable` or `uninvestable`, from a judgment on the business fundamentals and a judgment on management; either failing makes the company uninvestable. The projected returns inform the reader and never change the conclusion. The owner's principles are in `.agents/skills/stock-verdict/SKILL.md`, and the ten questions in `service/agents/shared/verdict-questions.md`.

## Data service

The data service collects the SEC filings, share prices and documents of US-listed companies into one Postgres database that holds every company, and builds the tables of figures a report shows. It lives in `service/` and runs in Docker (see "Runtime"). A peer is a company like any other, linked to the company it is a peer of by a row of `peer_link`.

### Using it from an agent

The `research-data` server is the running service, reached at the address in `.mcp.json` (see "Runtime"). It offers seventy-three tools, and none takes a `subject`. A tool runs the same operation as its route and returns the same answer; only `report_findings` has no route:

- `collect_company` — collects a company's financial statements from the SEC into the database, and saves each revenue breakdown that one axis of the filed rows settles by adding up to revenue, naming them in `chosen_breakdowns`.
- `collect_documents` — saves a company's recent annual report sections, the notes to its financial statements, results press releases, the filings of the last two years that announce an executive's departure or appointment, its proxy statement and its insider transactions as text files.
- `collect_price` — stores a company's latest closing share price and its share split history.
- `read_statement_as_filed` — shows one financial statement line by line, exactly as the annual report presents it.
- `propose_mapping` — tests a proposed source for a line item the service could not find, and saves it if every check passes.
- `declare_not_reported` — declares that a company does not report an income-statement or cash-flow line item, after checking that no row of the filed statement carries one of the line item's known tags.
- `declare_no_breakdown` — declares that a company reports no revenue breakdown of one kind (`segments`, `regions`, `products` or `channels`), so it is no longer listed as a gap.
- `record_text_figure` — records a figure quoted from a saved document, such as guidance in a press release. A text figure may quote only a document of its own company.
- `read_data` — reads stored rows from one table of the database. It lists `peer_links` among the tables, and returns `dimensions` and `members` as lists.
- `propose_breakdown` — tests a proposed breakdown of revenue by segment, region, product or sales channel, and saves it if its members add up to the company's revenue in every year it covers.
- `read_table` — builds one table of figures and returns it as Markdown, changing nothing. `read_table`'s description lists every name.
- `save_web_document` — saves one web page or PDF as text, such as a call transcript on a company's investor site, and says where; it never returns the text.
- `list_companies` — Lists every company the service knows, with its depth, its data age and the jobs waiting for it.
- `search_companies` — Searches the SEC's list of companies by ticker and by name.
- `request_load` — Asks for a company to be loaded and answers at once with the job that loads it.
- `request_refresh` — Asks for a known company's data to be collected again and answers at once with the job.
- `open_company` — Shows a company's status, and queues a refresh when its data is more than seven days old.
- `set_favourite` — Marks or unmarks a company as a favourite.
- `add_peer` — Links a company as a peer of another, and queues the peer's load when it is not loaded.
- `remove_peer` — Removes a peer link and leaves the peer loaded.
- `job` — Shows one job: its kind, company, status, progress and error.
- `list_figures` — Lists every figure a company has, each with its address, its label and its unit, and no values.
- `resolve_figure` — Shows one figure of a company by its address: its label, its unit and its value for each period, each with a status.
- `explain_figure` — Explains one figure of a company: what it means, how it was worked out, and where its latest value sits in the company's history and among its peers.
- `list_explanations` — Lists the stored explanations of one kind, such as panel types or statuses.
- `company_layout` — Shows a company's page: its layout template and every panel on it, in place.
- `list_panel_lines` — Lists what a company's page names: its shown panels, their series and the rows of their tables, without values.
- `panel_data` — Computes one panel's data for a company from stored figures.
- `arrange_layout` — Stores how one company's page is arranged: the order of its panels, their levels of detail, their titles and which are hidden. Not callable from inside a run.
- `save_panel` — Saves a panel on a company's page, replacing the company's panel with the same key.
- `replace_panel` — Replaces one panel, of a company or of a layout template, by its id.
- `remove_panel` — Removes one panel by its id.
- `list_layout_templates` — Lists the layout templates, each with its number of panels and of companies following it.
- `layout_template` — Shows one layout template with its panels.
- `create_layout_template` — Creates a layout template, empty or as a copy of another. Not callable from inside a run.
- `update_layout_template` — Renames a layout template, marks it as the default, or stores the order, levels and titles of its panels. Not callable from inside a run.
- `delete_layout_template` — Deletes a layout template and returns its companies to the default. Not callable from inside a run.
- `choose_layout_template` — Chooses the layout template a company's page follows. Not callable from inside a run.
- `save_layout_as_template` — Saves a company's page as a new layout template. Not callable from inside a run.
- `save_section` — Saves one research section of a company, replacing the one under that key, and checks it.
- `save_judgment` — Saves a judgment on one target of a company, replacing the one there, and checks its text.
- `confirm_judgment` — Confirms that a judgment still holds, stamping it with the company's latest period.
- `read_research` — Lists every research item of a company, saved or not, with its state and whether it needs renewal.
- `read_research_item` — Shows one research item with its text, sources, findings and fields.
- `save_verdict` — Saves a company's verdict from two judgments, replacing the earlier one, and checks its text.
- `read_verdict` — Shows a company's verdict with the projected yearly returns of this moment.
- `list_documents` — Lists a company's saved documents, newest period first.
- `search_documents` — Finds a phrase in a company's saved documents, whatever its case and spacing.
- `read_document` — Reads a range of numbered lines of one saved document.
- `save_projection_tree` — Stores a company's projection tree, with values for its cases.
- `set_projection_values` — Changes values of one projection case and recalculates every valued case.
- `set_projection_reasoning` — Sets the lens, the rationale and the assumptions' bases of a company's projection.
- `settle_projection` — Marks a company's projection as settled by the owner.
- `read_projection` — Shows a company's projection: its tree, its three cases and its state.
- `read_projection_tracking` — Shows whether each assumption of a company's projection is on track against what it has reported.
- `list_projections` — Lists every company's projection with each case's yearly return, share price and status counts.
- `start_run` — Starts agent work on one company and answers at once with the queued run.
- `run` — Shows one run: its status, result, error, tokens used and estimated price.
- `list_runs` — Lists runs of agent work, newest first.
- `list_run_kinds` — Lists the kinds of run that can be started, each with its default budget.
- `run_events` — Reads what a run did, as numbered events after a given number.
- `cancel_run` — Cancels a queued or running run. An agent cannot call it.
- `continue_run` — Continues a failed, cancelled or budget-reached run; only the steps not done run again. An agent cannot call it.
- `report_findings` — Records what a reviewer found on the step that calls it. Only an agent inside a run can call it.
- `define_kpi` — Defines a KPI to track for one company, replacing the one of that name; no value is stored.
- `record_kpi_value` — Records a KPI's value for one period, only if the quoted passage of a saved document holds that number.
- `list_kpis` — Lists a company's KPIs, each with its latest value and the period still waiting to be read.
- `read_usage` — Lists agent runs with the tokens and the estimated price of each, and totals per company and per kind of work.
- `preview_quarter_update` — Shows what a quarter update would renew for a company, with its budget, and changes nothing.
- `read_kpis_by_rule` — Reads a company's waiting KPIs from the same table row as their last value, with no agent.
- `send_message` — Sends the owner's question or follow-up about a company and answers at once with the run that writes the reply. Not callable from inside a run.
- `retry_message` — Sends a message again whose reply failed, was cancelled or reached its budget. Not callable from inside a run.
- `thread` — Shows a company's questions, latest activity first, each with its replies, its follow-ups and their state.

The collecting tools return a receipt: what was collected, what is missing, and which checks failed. They never return the data itself. Read the data back with `read_data`.

A first collection normally ends `complete_with_gaps`: some line items have no source yet, and some balance-sheet lines are not yet assigned to a line item. Close those gaps by reading the statement as filed with `read_statement_as_filed` and proposing mappings with `propose_mapping`.

Every line item has one of five statuses: `resolved`, `computed`, `unmapped`, `mismatch` or `not_reported`. A line that is `not_reported` has an empty value, because the company has no such line. The service sets it for a balance-sheet line once every balance-sheet line with an amount is assigned to a line item. For an income-statement or cash-flow line, only a `declare_not_reported` call sets it, and the declaration is applied again on every later collection, only to years where the service found no source. A declaration never hides a figure. Declarations are stored in the `declarations` table.

### Loading and refreshing a company

`request_load` stores the company and answers at once with a job; the worker collects its statements, its documents and insider transactions, and its price and share splits, with no agent. Read the job with `job` until its status is `done` or `failed`; a failed job says why in `error`, and asking again completes it. A company with no annual report on form 10-K is refused. A bank or an insurer loads with a warning that its statements do not fit the standard rows.

A company is loaded once a load has ended. `open_company` shows its status: its gaps (line items with no source, revenue breakdowns with neither a saved breakdown nor a declaration that there is none), `gaps.sentences` that sum both up and are also the company's `attention` sentences once a line item has a gap, `proposal_refusal`, the jobs waiting for it and the age of its data, and it queues a refresh when the data is more than seven days old. A load and a refresh apply the stored mappings, declarations and breakdowns, and save the breakdowns the filed rows settle. Neither a load nor a refresh starts an agent.

One worker runs. When it starts, it fails every job a restart interrupted, with "interrupted by a restart".

Only `long_term_debt`, `current_debt` and `short_term_investments` are counted as zero inside a metric, and only when their status is `not_reported`. The `inputs_not_reported` column of the `metrics` table names the inputs that were counted as zero.

Fiscal years are named the way the company names them, taken from what its annual reports state to the SEC. A share count that has been restated for a share split has the status `computed`, and its detail says so.

A fiscal year is a period of a year's length (52 or 53 weeks included) that the annual reports present, whatever day it ends on. When its ends stop being whole years apart, the company moved its year end; nothing names a company. Every full year on both sides is kept under its own name. The days between the last old year and the first new one are the transition period: a row of the `year_end_changes` table (`read_data`) and a sentence in `year_end_changes` of `open_company`, in the notes of the annual tables and in the panels that show it. Across a change:

- Annual growth, compound growth and the headline's comparison have no figure. Nothing compares two years that are not whole years apart.
- A quarter is compared with the quarter that ended a year earlier, whatever its number: Under Armour's `FY2023 Q1` with its `FY2021 Q2`. When none did, it is compared with the fourth quarter before if the quarters between them follow on, else there is no comparison, and the quarter's table says so. Quarters of the transition period are in no fiscal year and are not stored.
- A trailing twelve months adds four quarters only when they follow on from each other by date. Otherwise it is the last fiscal year plus the year to date, minus the same months a year earlier when those were not restated since, or empty with the reason.
- A projection made before the change answers `no_data` for the years after it, with the reason.

A company loaded before this rule is corrected at its next refresh, which reads the older annual reports.

The schema is the migrations under `service/src/solidus/storage/migrations/`; `make up` applies the pending ones. One writing call at a time may hold a company; a second waits about thirty seconds, then is refused with "another operation is writing to this database; try again shortly". Calls for different companies run side by side. A read never waits for a writer.

### Agent runs

`start_run` stores a run as `queued` and queues one `agent_run` job. The worker has two lanes: one loads and refreshes companies, the other works one run at a time. A run works in steps from the plan of its kind, and `run` shows them. `single_agent` is one agent of `service/agents/` with its input. `close_gaps`, with an empty request, runs `data-collector` for the company and each loaded linked peer that has a gap, then states what was closed and what is left. `read_kpis`, with an empty request, reads a company's waiting KPIs by rule, runs `kpi-reader` only for those still waiting, then names what is still missing. `research`, `judgment`, `propose_projection` and `verdict` are below, and `quarter_update` is under "Quarter updates". The steps of a run share its budget, and an agent may correct its work after a review at most twice. `continue_run` keeps the results of the steps that are done and takes a further amount as `budget_usd`, which a run that ended at its budget needs. Follow a run with `run` and `run_events`, or the stream, which sends each event with its number as `id`, resumes after `Last-Event-ID` or `after`, and sends `event: end`. The stream names each event by its kind, and the app listens by name: a new kind goes into `LOG_KINDS` or `CHANGE_KINDS` of `web/src/api/runs.ts`, or the app drops it.

**Review rounds.** A text is reviewed, fixed at most twice and reviewed after each fix. `prose-reviewer` reads it first, then once more, in the same conversation and handed its first points, judging only those and new text; only `fact-checker` reads after the second fix. A prose finding never withholds: the points of the last prose review are kept on the item as `fields.open_points`, change no state and are counted in the run's result. A finding of `fact-checker`, which also reports what the service's own check found, left after the second fix is withheld, then cut (step `cut.<subject>`): the writer deletes the statement it names, or adds the source the finding gives where it says only that a true claim names none, repairs only what depended on a deletion (a lost noun, a bold topic, a count, a link between items) and adds no new fact or figure. A section withheld this way stays withheld when its run saves it, until that run has read it for sense: `coherence-reviewer`, on the small tier, reads only the cut sections (step `check.<subject>.0`), the writer repairs what it names once (`repair.<subject>`), it reads again (`check.<subject>.1`), and `settle.<subject>` passes each section that is whole and that the service's check accepts. Continuing a run that cut without this check runs it. Where nothing was cut, the step `close.<subject>` releases what no such finding names, as far as the service's check allows, so a run stopped before this rule goes on under it.

`research` takes `{}` or `{"peers": ["LULU", "DECK"]}`, at most four, with a default budget of 25 estimated dollars. The service links the named peers, or keeps those already linked; with neither, `competitor-analyst` picks them. It waits for their loads and runs the steps of `close_gaps`; no writer or judge starts before that ends. Then one step writes each subject: `calls.<quarter>` for the latest eight quarters, `business`, `competitors`, `call_trends` once every call is settled, and `management` once the trends are. `prose-reviewer` and `fact-checker` review each subject (see "Review rounds"). `judgment-analyst` writes the nine standard judgments, `guidance_against_results` after the trends. The result names the peers and counts what passed, what was withheld, the open prose points and the judgments asked for, and names what was cut. It reads which sections passed or are withheld from what is stored, and names those stored as passed whose reviews the run never finished. `peers.load` fails when a peer cannot be loaded or is still loading after 30 minutes; load it, then continue the run.

`judgment` takes `{"target": "<target>"}` and writes that one judgment, with a default budget of 2 estimated dollars.

`propose_projection` takes `{}`, with a default budget of 5 estimated dollars, and is refused unless the company's depth is `researched` or `projected`. `projection-analyst` saves a tree, the three cases, the lens, the rationale and every basis, as an update when a projection is stored. The service then checks the proposal (`projections/usecases/proposal.py`): it needs every case valued, a lens, a rationale, a basis for every assumption, a `revenue` computed by a formula and at least one assumption tracked against a reported figure. Problems go back to the analyst once, all together; the step `confirm` fails the run with those that remain. A proposed projection is not settled.

`verdict` takes `{}`, with a default budget of 5 estimated dollars, and is refused unless the company has a passed research item besides the verdict and its projection's state is `settled`. `verdict-analyst` answers the ten questions, decides the two judgments and calls `save_verdict`; `prose-reviewer` and `fact-checker` review the text (see "Review rounds"). A finding of the fact-checker left after the second fix is named in the result, and the verdict is never cut or withheld for it. The step `confirm` fails the run when no verdict is stored.

An agent is offered only the tools its definition names, and may write only to the run's company and its linked peers. A run ends `completed`, `failed`, `cancelled` or `budget_reached`; a worker restart ends it `failed` with "interrupted by a restart". Its usage is tokens per model and a price estimated at API list prices. A run draws on the owner's subscription. A tier names a model family; the runtime, the Claude Code release inside `claude-agent-sdk`, picks the newest model of it that it knows, and usage names the exact model that answered.

`read_usage` lists runs newest first, 50 unless `limit` says otherwise and at most 100, filtered by `company`. Its totals, over all runs, per company and per kind of work, cover every matching run. The kind of work of a one-agent run is `single_agent/<agent>`. A refusal lists every reason, and the route answers 422.

`projection-analyst` argues from the research items and follows `shared/lens.md`. `verdict-analyst` follows the same lenses and `shared/verdict-questions.md`. The research agents are `business-analyst`, `competitor-analyst`, `management-analyst`, `call-analyst` and `call-trend-analyst`, which write sections, `judgment-analyst`, which writes judgments, and the reviewers `prose-reviewer`, `fact-checker` and `coherence-reviewer`, which only report findings. A `Sections you write:` line names each writer's keys. A task input is lines: `Company:`, `Task:` (`write`, `pick_peers`, `judge`, `renew` or `review`), then `Sections:` or `Target:`, and `Panels:` when the page has panels; each definition says what it does with them. A definition lists service tools only, at most twelve except `company-assistant`, and every file under `service/agents/` is at most 600 words.

### Quarter updates

A quarter update renews what a new quarter made old in a researched company, without a second research run. `preview_quarter_update` answers with no agent: whether an update is offered and why not, the new quarter, the sections and judgments it can renew, the KPIs that wait, how many items wait for a research run because the annual report renews them, and the budget. It is offered when the company's depth is `researched` or `projected`, a section other than the verdict is saved (a judgment alone is no research), and the new quarter's call section is missing or an item renewed by quarter needs renewal. The component `quarter_updates/` holds that rule, and the plan of the run checks its request against the same function.

`quarter_update` renews what a new quarter made old, with a default budget of 5 estimated dollars, and is refused with the reason of `preview_quarter_update` when that offers nothing. The request may hold `sections` (keys), `judgments` (targets) and `kpis` (`false` leaves out `kpi-reader`); a field left out takes what is selectable after the refresh. The step `refresh` refreshes the company, waits for it, and fixes the selection as lines of its text, `section <key>` or `judgment <target>`, because a saved item is no longer selectable; the plan reads the selection only from there. Then the waiting KPIs are read as in `read_kpis`, the new call section and `call_trends` go through the review rounds, and `judgment-analyst` confirms or replaces each selected judgment. `call_trends` waits for the call section, and `guidance_against_results` for the trends. The result names the sections that passed, those withheld and what was cut, counts the open prose points, counts the judgments renewed and names what still needs renewal.

### Questions

Each loaded company has one history of the owner's questions, with their follow-ups. It is apart from the research: a reply changes no section and no judgment. `send_message` stores a message and starts a `single_agent` run of `company-assistant` with a budget of 1 estimated dollar. The table `thread_message` holds the owner's messages only; a reply's state, text and usage are those of its run. A company has one reply at a time. `retry_message` gives a message whose reply failed, was cancelled or reached its budget a new run in the same place. Neither can be called from inside a run.

Every reply is a new conversation, so all it knows of earlier ones is the question's group, which `threads/usecases/reply_input.py` writes into its input. A text holds at most 4000 characters. `thread` groups, filters (`search`) and pages (`limit`, at most 50) in the use case, latest activity first.

The assistant's nine writing tools are `start_run`, used when the owner asks for work; `save_panel`, `replace_panel` and `remove_panel`, used when the owner asks for a panel to be made, changed or removed; `define_kpi` and `record_kpi_value`, used when such a panel needs a number the company reports and the service does not hold; and `set_projection_values`, `set_projection_reasoning` and `settle_projection`, used on the owner's word about the projection. `test_research_files.py` holds that set as `ASSISTANT_WRITING_TOOLS`; a stage that gives the assistant another writing tool adds it there.

The page is `/companies/<TICKER>/questions`, built from `web/src/features/thread/`, and is reached from the company's page: its Overview tab shows the latest questions and the box to ask one.

### Figure addresses

Every stored figure of a loaded company has one address: the company, the source (`line_item`, `metric`, `breakdown`, `text_figure`, `kpi` or `projection`), the name and the period type (`FY`, `Q` or `TTM`). `list_figures` shows every address a company has, with its label and unit and no values. `resolve_figure` returns one figure: a point per period with the fiscal year, the quarter, the period end, the value and a status. Values are the stored numbers, not scaled to millions.

A breakdown member is named `<breakdown>/<member>`, such as `segments/North America`, and has annual values only. A text figure has an address when its period is written `FY2026` or `FY2026 Q4`. A KPI has an address for its own period type, `FY` or `Q`, also while it has no value. A projection figure is named `<case>/<figure>`, such as `base/revenue`, has annual values only, over the five projected years, each with the status `projected`, and exists for every node and derived figure of a case that has values. The share price and the yearly return of a case have one year only and no address; `read_projection` returns them. A line the company does not report keeps the status `not_reported` and an empty value. A metric or a breakdown member with no value has the status `unmapped`.

A resolve is refused with a sentence that says what is missing: the company, the source, or the name with that period type.

### KPIs

A KPI is a number that only one company reports, such as stores opened. `define_kpi` stores its name (`stores_opened`), label, meaning (at most 40 words), unit (`USD`, `USD per share`, `percent` or `count`), period type (`FY` or `Q`) and the kind of document that reports it. Defining a name again replaces it; the unit and period type cannot change once it has values.

`record_kpi_value` stores a value for a period written `FY2026` or `FY2026 Q4` only after checking that the quoted passage of that saved document of the company holds the number with its scale. Recording a period again replaces its value. A value from a table row keeps the row's label and cell. For a web page only a fingerprint of the passage is kept. A refusal lists its reasons: the route answers 422 and both the route and the tool return `error` and `reasons`.

`list_kpis` returns at most 200 KPIs, each with its latest value and the period waiting to be read, and how many more follow. When the company's latest period of a KPI's type has no value, `open_company` says so under `waiting`, such as `FY2026 Q2 filed, 3 KPIs not yet read`. Nothing is read automatically.

`read_kpis_by_rule` reads each waiting KPI, with no agent, from the document of its kind for the new period: the annual report section that ends with the period, or the first press release at most 100 days after it. It takes the number in the same cell of the row that carries the label of the last value, stores it with origin `rule` only when exactly one such row passes the quoted-figure check, and otherwise says why. A `web` KPI, and one whose last value was not read from a table row, is left to the `read_kpis` run, whose values have origin `agent`.

The tables are `kpi` and `kpi_value`.

### Explanations

`explain_figure` returns a figure's label, unit and stored entry, and three things computed when it is read: a metric's formula worked with the company's own figures, where the latest value sits among the latest ten annual values, and the latest annual value of each linked peer. Beside every value stands its `text`, written as the tables write it. A KPI is explained by its own label and meaning. `period_type` is `FY` unless given. `list_explanations` lists the entries of one kind: `line_item`, `metric`, `breakdown`, `source`, `panel_type`, `judgment_level` or `status`.

The entries are Python data in `service/src/solidus/explanations/usecases/*_entries.py`. A new line item, metric, breakdown kind, figure source, panel type, judgment level or status needs an entry, and a new metric route needs its formula text; the unit tests under `service/tests/unit/explanations/` fail without them.

### Panels

Every table and chart on a company's page is a stored description: a key, a type (`line`, `bar`, `bar_line`, `table`, `figure`, `assumption_actual` or `built_table`), a title and its series, each a figure (`source`, `name`) or a formula over named figures. A `built_table` panel names one catalogue table. A panel stores no value; `panel_data` computes it from the stored figures when asked.

A panel belongs to one layout template or to one company. A company follows the default template, at first `Standard`, unless it has a row of `company_layout`, and its page is the template's panels with its overrides, without the hidden ones, plus its own panels. `replace_panel` or `remove_panel` on a template panel changes it for every company on that template. A run cannot replace or remove a template panel: called from inside a run, both refuse it, so an agent changes only the company's own panels.

A template is created empty or as a copy, renamed, marked as the only default, arranged and deleted; `Standard` is neither renamed nor deleted, and the default is not deleted. A template's panels carry a tab, which every copy keeps, and no `basis`, as that depends on what a company has. `choose_layout_template` sets the one a company follows, and `save_layout_as_template` copies a company's page into a new one, naming in `not_copied` the panels over figures only that company has.

**Tabs.** Each panel stands on one of seven tabs: `overview`, `growth-returns`, `cash-debt`, `sales-mix`, `statements`, `peers`, `insiders`. `company_layout` answers `tabs`, all seven with their labels in order, and the `tab` of each shown, hidden and default panel. A panel saved without a tab goes to `overview`, a saved or replaced panel keeps the tab it has, and an unknown tab is refused with the valid ones.

**Order, level and arranging.** Beside its description a panel has a place, a level of detail (`glance`, `trend` or `all_data`) and a tab. Places are one list over the whole page, and a tab shows its panels in that order. No position or size is stored or accepted. The template's panels come first and the company's own after them; once a company has arranged its page, the panels with a place of their own come first and the other template panels follow. A new panel stands last, at the default level of its type. `arrange_layout` stores for one company, and changes no template, any of: `order`, a list of panel ids from first to last, which panels left out follow in their present order; `panels`, each a `panel_id` with any of `level`, `tab`, `title` and `hidden`, where a `null` level, tab or title returns to the default; and `reset`, which removes every place, level and tab before the rest of the call and keeps titles and hidden panels. A panel that changes tab stands last unless `order` names it. A template panel's changes are a row of `panel_override`, a company's own panel's are in its row of `panel`; a company's own panel returns to `overview` and to its type's level. A hidden panel loses its place and keeps its tab, a company's own panel cannot be hidden, and a refused arrangement lists every reason and stores nothing. The layout also answers the hidden panels and the `defaults`, each panel's default level and tab in the default order.

**Sizes.** `sizes` holds a panel's width at each of the three levels, in columns of a grid of 12, and no height: a panel is as tall as its content. `panel_rules.py` sets it by type and tab.

**Periods.** The layout answers `latest_periods`, the latest fiscal year and quarter, and each panel's `basis`: `switches` when a series that names no period type of its own has quarterly figures, else `annual`, `quarterly`, `as_filed` or `trades` (`basis.py`). An `annual` panel asked for quarters answers with its years, `period_type` `FY` and `follows_period_switch` false.

**Previews.** A table of `panel_data` carries `preview_rows`, the places of the rows shown at `trend`, in order. `service/src/solidus/reports/tables/previews.py` names them, by figure name and, for the statements as presented, by XBRL concept; a table it does not name previews its first eight rows.

**Gaps and finding.** `panel_data` answers `gap`, one line naming the annual gaps among the line items a panel shows or is computed from, at most three by name; it is empty for quarterly data. `gap_notes` gives the same sentence by sentence, each with the `fiscal_years` it concerns, all of them among the years the answer holds, so a view that draws fewer years shows only the notes that touch them. `list_panel_lines` lists every shown panel, its series and the rows of its table with their tab and abbreviations, so a figure is found without reading each panel; the abbreviations are in `panel_lines.py`.

**Headline.** `panel_data` also answers the `headline`: the value in the company's latest fiscal year, or latest quarter when the panel is quarterly, the value it is compared with and that period's name, the change in percent and the five latest values, after any transform and whatever `limit` is. A balance-sheet amount in a quarterly panel is compared with the end of the previous quarter, everything else with the same period a year earlier. Where the figure has no value in the latest period, it has no value and no change, and `last_known` names the last period that has one. `change_pct` is empty for a percentage and when either value is missing, zero or negative. `headline.py` says which series leads for each type; a built table has a headline only when every column after the first is a fiscal period. For a bar over every member of a breakdown the headline is the share of the largest member, `members` holds each member's latest amount and growth, and `table` the breakdown's table.

`save_panel` and `replace_panel` refuse a panel with every reason at once, each saying what would pass: the route answers 422 and both the route and the tool return `error` and `reasons`. A panel that no longer validates is returned as `broken`, and a series whose figure is gone as `missing`, without failing the others.

The tables are `layout_template`, `panel`, `company_layout`, `panel_override` and `seeded_panel`. `make up` applies the migrations and then adds to `Standard` each standard panel whose key `seeded_panel` does not hold, so a removed standard panel does not come back. The standard panels are in `service/src/solidus/panels/usecases/standard_panels.py`, and what each type takes is in `panel_rules.py`.

### Stored projections

A company has at most one stored projection: a tree of figures (at most 60 nodes), the values of its bull, base and bear cases, and the years calculated from them. It needs a loaded company with a closing price; unfinished research does not stop it.

- `save_projection_tree` replaces the tree. A node with a `formula` is computed; one without is an assumption whose values each case gives. A node's `reported` address gives its base-year value, else its `base_value`; it may not be a projection figure.
- The first values of a case carry every assumption for five years; later calls may carry one entry. A save that changes the base year or the set of assumptions is refused unless `values` carries every assumption of every case that had values.
- Every write recalculates all valued cases on the stored price of that day, in one transaction under the company lock. A refresh changes nothing in a stored projection.
- A projection has a lens (`growth`, `quality-growth`, `value`, `dividend` or `speculative`), a rationale of at most 300 words and, for each assumption, a basis of at most 60 words. `set_projection_reasoning` replaces the parts it is given and keeps the others; it recalculates nothing and counts as a change. A rationale or basis with a table, a heading, an excluded phrase or a figure that is not stored is refused. A saved tree keeps them; a node that is removed or gets a formula loses its basis.
- `settle_projection` needs all three cases valued, a lens and a basis for every assumption. The `state` is `proposed`, `settled` or `changed_since_settled`, and a settled company has the depth `projected`.
- A run of kind `propose_projection` proposes one (see "Agent runs"), and it is settled in a question and its follow-ups: `company-assistant` reads the stored projection before every answer about it, stores a change on the owner's word, takes no reason from the share price, a chart or a short-term event, opens the changed basis with "The owner settled" and settles when the owner says so. The rules are `service/agents/shared/settling.md`, and the lenses `shared/lens.md`.
- A refusal stores nothing and lists every reason in `reasons`; the route answers status 422.

Tracking says whether each assumption (a node with no formula) that names a reported figure holds. The rule is `figures/tracking.py::tracking_status`; no operation takes a status, and none is stored.

- The assumed value is compared with the figure's `FY` value for the latest fiscal year after the base year, within the five projected years, that has one and ended whole years after it.
- It is `on_track` within 5% of the absolute assumed value, or within 1.0 point for a `percent` node; `ahead` when better by more, `behind` when worse by more. Higher is better unless the node says `lower`.
- A year in progress is judged on the `TTM` value of quarter 1 to 3 and returned apart. The counted status is the completed year's, else the year in progress's, else `no_data`.
- `list_projections` filters by company (`query`), `status` and `min_return_pct`, the last two read in `case` (`base` when empty), and pages with `limit` (50, at most 200) and `offset`.

### Tables and cited figures

The service builds each table from the database: the ten-year statements, returns, growth, cash spent, quarterly results, insider transactions, a company beside its peers, the latest statements as the company presents them and revenue by segment, region, product or channel. Amounts are in millions of US dollars, share counts in millions to one decimal, per-share figures in dollars to the cent and percentages to one decimal. A line the company does not report reads `not reported`, an unresolved line reads `—`, and no table shows a tag name.

The revenue tables need a breakdown. Every collection saves one for each name with no saved breakdown whose axis settles it: `segments` the business segments axis, `regions` the geographical axis, `products` the product or service axis, `channels` the sales channel axis. The members are all the rows of the latest annual report that carry only that axis, at least two with different labels, and they must add up to revenue; the range starts where the unbroken run of years that add up starts. A saved breakdown is never touched by this.

For a name still listed as a gap, or to replace one, read the `segments` rows of the latest annual report with `read_data`, and propose the members with `propose_breakdown`: each member's tags are the second entries of one row's `dimensions`. The service saves it only when the members add up to the company's revenue, and applies it again on every later collection. A later year that stops adding up gets no figures and a failed check. When a company reports no breakdown of a kind, close the gap with `declare_no_breakdown`. It is refused when a breakdown of the name is saved or the filed rows settle one. The declaration is kept across loads and refreshes, is listed by `read_data` as `no_breakdown_declarations`, and has no effect once a breakdown of the name is saved.

The rules below for writing a figure are what the check of a saved section or judgment applies. A figure the text cites must equal, once rounded to the precision written, a figure the company has by its address, a figure of a built table, or a figure recorded with `record_text_figure`. A number written with a currency sign, a percent sign, a scale such as million or billion, or per share is a figure; a number written with none of those marks is not checked, so every amount in a sentence carries its own unit.

- Write the scale with every amount: `$46.4 billion`. A number never takes its scale from a neighbour, so write `$1.5 billion to $2.0 billion`, never `$1.5 to $2.0 billion`.
- Write per-share amounts to the cent: `$2.10 per share`. A dollar amount with no scale counts as a per-share figure only when it is written to the cent in a sentence about per-share amounts.
- A figure is read across a wrapped line: a number at the end of a line takes its percent sign or scale from the start of the next.
- State the two figures, never a difference or ratio you calculated from them.

### Research items

Research is stored as items in the database. A **section** is prose under a key of the catalogue (`research_items/usecases/catalogue.py`): the eleven fixed keys and `calls/<quarter>`, such as `calls/FY2026Q1`; `verdict` is saved with `save_verdict` only. A **judgment** is a level (`fine`, `watch`, `concern`), at most 80 words and at least one source (a figure, a saved document or a table) on a target: `statement:<key>`, `line:<source>:<name>`, `panel:<id>` or `kpi:<name>`. Saving a key or a target again replaces it.

A section shows a panel of the company's page with a line that holds only `[[panel:<id>]]`; the line counts as no word and holds no figure. A reference to a panel that is not on the page, hidden ones included, or one that shares its line with other text, is refused, and so is a judgment on such a panel.

Every save is checked with no agent and answers `passed` or `has_findings` with each finding's rule, line and sentence: an unstored figure, an unreadable or ambiguous scale, a table, a heading, too many words or an excluded phrase. A wrong input is refused with every reason at once. Each item records the company's latest period; `read_research` shows which need renewal, and `confirm_judgment` restamps a judgment that still holds. A company with a passed item has the depth `researched`, and `open_company` lists the items that need renewal under `waiting`.

### The stored verdict

A company has at most one verdict: the section `verdict`, at most 900 words, with two judgments, `business_fundamentals` and `management`, each `passes` or `fails`. The service computes the conclusion (`figures/verdict.py::conclusion`): `investable` when both pass, else `uninvestable`. No operation takes a conclusion.

- `save_verdict` needs a settled projection and a body in which each of the ten questions (`research_items/usecases/verdict_questions.py`) opens a paragraph in bold, in order, with a paragraph opening `**Judgment:**` after the fifth and the tenth. A refusal lists every reason. The text is checked like any section's.
- `read_verdict` answers `missing`, `passed` or `has_findings`, and gives the bull, base and bear returns of the stored projection at that moment. They are never stored with the verdict and never change the conclusion. `projection_changed_since` is true when the projection was changed after the settling the verdict rests on.
- A later annual report makes it need renewal.

### Documents

The service saves documents under the documents directory (`.raw/documents` unless `RESEARCH_DOCUMENTS_DIR` says otherwise, gitignored), and a document's path starts with its ticker, such as `NKE/web/transcript.md`. The `documents` table keeps the page's address and the time it was saved for a web page.

`save_web_document` fetches a page or PDF that the company itself published, such as a call transcript or a results presentation, and saves its text under `<TICKER>/web/`. A figure recorded from such a document with `record_text_figure` keeps only a fingerprint of its passage, never the words, so the database holds none of a third party's text. The figure can be traced again by fetching the page again and finding the passage with the same fingerprint, while the page stays published and unchanged; the service does not do this by itself.

A request to any site other than the SEC sends the user agent `research-data`, never `SR_SEC_USER_AGENT`. The SEC refuses that user agent, so SEC filings are saved with `collect_documents`, not `save_web_document`.

An agent with no file system reads the saved documents with `list_documents`, `search_documents` and `read_document`. They read only a path the `documents` table lists for the named company, inside that company's folder, and write nothing. A search finds a literal phrase within one line, at least three characters, and returns at most 50 passages. A read returns at most 200 lines and 30,000 characters, cuts and marks a line over 4,000 characters, and counts in `left_out` the lines it kept back, so the next call starts at `to_line + 1`.

### Using it from a browser or `curl`

The same operations are available over HTTP, all under `/api`. With `APP_BASE_PATH` set, as on TEST, every path here and `/mcp` and `/docs` start with it:

```bash
make up
curl http://localhost:8321/api/health
make down
```

The port here and below is the default; `make status` prints this checkout's address.

| Operation | Route |
|---|---|
| health check | `GET /api/health` |
| `collect_company`, `collect_documents`, `collect_price` | `POST /api/companies/{ticker}/collect`, `…/documents/collect`, `…/price/collect` |
| `read_statement_as_filed` | `GET /api/companies/{ticker}/statements/{statement}/{fiscal_year}/as-filed` |
| `propose_mapping`, `declare_not_reported`, `record_text_figure`, `propose_breakdown`, `declare_no_breakdown`, `save_web_document` | `POST /api/companies/{ticker}/mappings`, `…/not-reported`, `…/text-figures`, `…/breakdowns`, `…/no-breakdown`, `…/web-documents` |
| `read_data` | `GET /api/tables/{table}`, filtered by query parameters |
| `read_table` | `GET /api/companies/{ticker}/report-tables/{table}` |
| `list_companies` | `GET /api/companies` |
| `search_companies` | `GET /api/companies/search?query=…` |
| `request_load` | `POST /api/companies/{ticker}/load` |
| `request_refresh` | `POST /api/companies/{ticker}/refresh` |
| `open_company` | `GET /api/companies/{ticker}` |
| `set_favourite` | `PUT /api/companies/{ticker}/favourite` |
| `add_peer` | `PUT /api/companies/{ticker}/peers/{peer}` |
| `remove_peer` | `DELETE /api/companies/{ticker}/peers/{peer}` |
| `job` | `GET /api/jobs/{id}` |
| `list_figures` | `GET /api/companies/{ticker}/figures` |
| `resolve_figure` | `POST /api/figures/resolve` |
| `explain_figure` | `GET /api/companies/{ticker}/figures/explain` |
| `list_explanations` | `GET /api/explanations` |
| `company_layout` | `GET /api/companies/{ticker}/layout` |
| `list_panel_lines` | `GET /api/companies/{ticker}/layout/lines` |
| `panel_data` | `GET /api/companies/{ticker}/panels/{id}/data` |
| `arrange_layout` | `PUT /api/companies/{ticker}/layout` |
| `save_panel` | `POST /api/companies/{ticker}/panels` |
| `replace_panel`, `remove_panel` | `PUT`, `DELETE /api/companies/{ticker}/panels/{id}` |
| `list_layout_templates`, `create_layout_template` | `GET`, `POST /api/layout-templates` |
| `layout_template`, `update_layout_template`, `delete_layout_template` | `GET`, `PUT`, `DELETE /api/layout-templates/{id}` |
| `choose_layout_template` | `PUT /api/companies/{ticker}/layout-template` |
| `save_layout_as_template` | `POST /api/companies/{ticker}/layout/save-as-template` |
| `save_section`, `save_judgment` | `PUT /api/companies/{ticker}/sections`, `…/judgments` |
| `confirm_judgment` | `POST /api/companies/{ticker}/judgments/confirm` |
| `read_research`, `read_research_item` | `GET /api/companies/{ticker}/research`, `…/research/item` |
| `save_verdict`, `read_verdict` | `PUT`, `GET /api/companies/{ticker}/verdict` |
| `list_documents`, `search_documents`, `read_document` | `GET /api/companies/{ticker}/documents`, `…/documents/search`, `…/documents/lines` |
| `save_projection_tree` | `PUT /api/companies/{ticker}/projection` |
| `set_projection_values` | `PUT /api/companies/{ticker}/projection/cases/{case}/values` |
| `set_projection_reasoning` | `PUT /api/companies/{ticker}/projection/reasoning` |
| `settle_projection` | `POST /api/companies/{ticker}/projection/settle` |
| `read_projection` | `GET /api/companies/{ticker}/projection` |
| `read_projection_tracking` | `GET /api/companies/{ticker}/projection/tracking` |
| `list_projections` | `GET /api/projections` |
| `start_run` | `POST /api/runs` |
| `run`, `list_runs` | `GET /api/runs/{run_id}`, `/api/runs` |
| `list_run_kinds` | `GET /api/run-kinds` |
| `run_events` | `GET /api/runs/{run_id}/events` |
| `cancel_run` | `POST /api/runs/{run_id}/cancel` |
| `continue_run` | `POST /api/runs/{run_id}/continue` |
| `read_usage` | `GET /api/usage` |
| `preview_quarter_update` | `GET /api/companies/{ticker}/quarter-update` |
| none | `GET /api/runs/{run_id}/events/stream` |
| `define_kpi` | `PUT /api/companies/{ticker}/kpis/{name}` |
| `record_kpi_value` | `POST /api/companies/{ticker}/kpis/{name}/values` |
| `list_kpis` | `GET /api/companies/{ticker}/kpis` |
| `read_kpis_by_rule` | `POST /api/companies/{ticker}/kpis/read-by-rule` |
| `send_message` | `POST /api/companies/{ticker}/thread` |
| `retry_message` | `POST /api/companies/{ticker}/thread/{message_id}/retry` |
| `thread` | `GET /api/companies/{ticker}/thread` |

While it runs, `http://localhost:8321/docs` lists every operation. The local stack answers only on this machine, and it has no authentication: anything running on this machine can use it.

## Frontend

The API serves the built app under the base path, and any address below it that is not under `/api` or `/mcp` answers the app's page, so the same image works under any base path: links, assets and calls are relative to the page's `<base>` tag, which the API rewrites. Every colour, size and space is a token of `web/src/ui/tokens.css`; a value `designs/visual-spec.md` lacks is one to ask the owner for.

| To | Do |
|---|---|
| Install the packages | `make web-install` |
| Work with reload against this checkout's stack | `make web-dev` |
| Build into `web/dist` | `make web-build` |
| Lint, type-check, test, check the API types and build | `make web-check` |
| Run the browser path, its API mocked | `make web-end-to-end` |

The types in `web/src/api/` are generated from the service's OpenAPI description, which `python -m solidus.app openapi` prints with no database and no setting. After a change to a route or to its answer, run `pnpm --dir web generate-api-types`; `make web-check` fails until the committed files match. Node is version 26, and `packageManager` in `web/package.json` names the pnpm that `make`, CI and the image use.

The page at `/usage` shows what `read_usage` answers: the totals and the runs, filtered by the company in the address (`?company=NKE`). It is in `web/src/pages/usage/`, and its browser path in `web/e2e/usage.spec.ts`; `web/e2e/support.ts` holds the api mocks every browser path uses.

A list entry of a company carries `attention`, the sentences that say what needs the owner, and `revenue`, its last five years and the latest growth. The service words and orders them; the browser computes no figure and does not sort.

The company page, `/companies/<TICKER>`, is in `src/pages/company/`: the status banner, the annual or quarterly switch (`?period=quarterly`), refresh, the layout's panels in tabs and the peers. The Overview tab ends, outside what Arrange moves, with the research at a glance, the latest questions and the box to ask, so it stays when no panel is on it. One tab shows at a time, named by the fragment of the address (`#cash-debt`, or `#panel-7` for the tab of a panel; `pageTabs.ts`), and a tab with neither panels nor fixed content is left out. A tab is mounted when first opened, so only its panels ask for data, and is then kept hidden. "Find a figure" searches every tab from `list_panel_lines`. Each panel reads its own data under `['panel-data', ticker, panelId, periodType]` and the layout is under `['layout', ticker]`; invalidate those keys to make the page read again. A panel type is added by a folder in `src/panels/` and an entry of `src/panels/registry.ts`; the frame draws Glance for every type and the registry's component draws Trend and All data.

A chart's controls are in `src/panels/chart/`: the legend's buttons turn series off, `RangeControl` chooses the periods under the plot, `Inspect` shows and speaks one period's exact values, and "Larger view" repeats the chart in a dialog. The series and the range are kept in `chartViews.ts`, per company, panel and frequency, until the page is reloaded; nothing is stored. A new chart type gets all of it by calling `useChart` for what to draw, drawing it inside `ChartPanel` with its `larger` property passed on, and being listed in `CHARTS` of the registry. `web/e2e/chart.spec.ts` measures that no label covers another, at 390 and 1440 pixels, with each series off and each range.

`ExplainControl` in `src/features/explanations/` explains a target in place: a figure, a panel, or a term such as a status or a judgment level. The frame puts one under every panel title, and a table draws a row with `ExplainRow`, which adds the control when the row stands for a figure. Nothing is read before a control opens, and an answer is kept for the session; a refresh or a run that ends, a changed peer and the end of a new peer's load drop the company's `['explain', ticker]`.

"Arrange" on the company page opens `/companies/<TICKER>/arrange`, in `src/pages/arrange/`, on the tab that was open: one tab's panels as rows, moved within the tab by drag, arrow keys or buttons; "Arrange tab" to choose among all seven; the selected panel's "Move to tab", title and level, hiding or deleting; the hidden ones, which "Restore" returns to their own tab; and "Reset". Nothing is saved before "Done", which sends one `PUT` of what changed and then a `DELETE` for each of the company's own panels removed, and returns to the selected tab. The page knows no panel type.

Its section "Layout template", in `src/pages/arrange/templates/`, chooses the company's template, saves the page as a new one, and turns "Apply to" from the company to the template: the same rows then arrange the template itself, nothing can be hidden or reset, and "Save for <n> companies" sends the change to the template. "Manage templates" opens `/layout-templates`, in `src/pages/layout-templates/`, which creates, copies, renames, marks as default and deletes. The hooks are in `src/api/templates.ts` under `['layout-templates']` and `['layout-template', id]`; every write of a template also reads every company's layout again. The browser path is `web/e2e/templates.spec.ts`.

Runs are in `src/features/runs/`, for every kind of run. `RunProgress` takes a run's identifier and shows the whole run; `StartRunDialog` confirms a kind, a company, a request and a budget; `useRunEnded` reads a company's queries again when its run ends. The hooks are in `src/api/runs.ts`. The company page shows the company's working run and the one named by `?run=<id>`, and offers "Close gaps" in the status banner. `/runs`, in `src/pages/runs/`, lists all runs and opens the one `?run=<id>` names. "Runs" in the navigation carries a dot while any run waits or works, so every mocked api of a test answers `GET /api/runs`.

Research is in `src/features/research/`, read once for every view by `useResearch` of `src/api/research.ts` under `['research', ticker]`, which a confirmed judgment and an ended run invalidate. The company page shows it without prose (`ResearchOverview`) and marks each passed judgment on what it targets (`judgmentLookup`, `JudgmentMarker`). The reading page, `/companies/<TICKER>/research`, is in `src/pages/research/`; `anchors.ts` names the address of each section and judgment on it. A request starts a run of kind `research` or `judgment` through `StartRunDialog`, and `ResearchAnnouncer` says what a new read brought. The browser paths are `web/e2e/research.spec.ts` and `web/e2e/judgment-markers.spec.ts`.

The quarter update is in `src/features/quarter-update/`: `QuarterUpdateOffer` stands beside "Refresh" on the page of a loaded company while `preview_quarter_update` offers an update and no run of the company waits or works, and opens `QuarterUpdateChecklist`, whose choice `request.ts` turns into the request of a `quarter_update` run. The hook is in `src/api/quarterUpdate.ts` under `['quarter-update', ticker]`, which an ended run, an ended refresh and a confirmed judgment invalidate. Every mocked api of a company page answers `GET /api/companies/<TICKER>/quarter-update`. The browser path is `web/e2e/quarter-update.spec.ts`.

A company's projection, `/companies/<TICKER>/projection`, is built from `src/features/projection/` and `src/pages/projection/`: the three cases side by side, the verdict, the lens with the rationale and each basis, the table of one case, whose assumptions are edited in place, and their tracking. It links to the company's questions, where the projection is settled, and has no Settle button. "Propose a projection", or "Propose again", starts `propose_projection`, and the page follows the company's working run of that kind. "Get the verdict" does the same for `verdict` and is disabled until the projection is settled; both are a `CompanyRunAction`. The verdict's text is not on this page: "Read the verdict" links to `/companies/<TICKER>/research#section-verdict`. `rows.ts` arranges the service's answer into rows and computes no figure. Every projection is listed at `/projections` (`src/pages/projections/`), and a home row shows its company's base case. The hooks are in `src/api/projections.ts` under `['projection', ticker]`, `['projection-tracking', ticker]`, `['verdict', ticker]` and `['projections', filters]`; a saved value, an ended proposing run and an ended reply invalidate the first three through `invalidateProjection`. The browser path is `web/e2e/projection.spec.ts`.

## Working on the code

Read this first. `make` lists every command.

From a new checkout to a verified change:

1. In a worktree, `make setup` writes `.env` and copies the SEC cache from the main checkout. In a clean clone, copy `.env.example` to `.env` first and fill it in (see "Runtime"); `make setup` is for worktrees only.
2. `make test T=service/tests/unit/<path>` while you work, then `make test`.
3. `make test-postgres` when you touch storage, jobs or a migration.
4. `make up` builds the image and starts the stack.
5. `make load TICKER=NKE`, then look with `make sql Q="select ..."`, `make logs` or `curl`.
6. `make check` runs what CI runs, the frontend included.
7. `make down`.

Each worktree has its own stack: its own containers, database, image tag, host ports and test database. So worktrees run stacks and tests side by side. The main checkout keeps the defaults. The tools are the exception: a session, in a worktree or not, uses the TEST server unless it is pointed at a local stack (see "Working against the local stack"), so it does not try a change under `service/` by itself.

### What a new operation touches

In `service/src/solidus/`:

- `<component>/ports/operations.py` and `<component>/usecases/`: the operation and its use case
- `interfaces/wire/descriptions.py`: the text the route and the tool share
- `interfaces/http/<area>_routes.py`: the route, its function named like the operation
- `interfaces/mcp/<area>_tools.py`: the tool, with the same name and arguments, and its scope: `READS`, `writes("<parameter naming the company>")`, `OWNER_ONLY` or `FROM_A_RUN`. A tool called from an agent's run may write only to the run's company and its linked peers
- `interfaces/http/answers.py`, `interfaces/mcp/answers.py`: a new kind of error
- `interfaces/wire/tool_names.py`: a tool that has no route, in `TOOL_ONLY`
- For a new component or area: `interfaces/wire/operations.py`, `interfaces/http/app.py`, `interfaces/mcp/server.py`, `app/runtime.py`

In `service/tests/`:

- `fakes/operations.py`
- `fakes/tool_scopes.py`: what the new tool does to the data
- `unit/architecture/test_route_tool_parity.py`: the count of operations and `OPERATION_MODULES`
- `unit/architecture/test_layers.py`: a new allowed import
- `unit/interfaces/http/test_http_api.py`, `unit/interfaces/mcp/test_mcp_server.py`, `unit/interfaces/wire/test_descriptions.py`

In this file: the tool list, its count and the route table.

### Parallel branches

A migration takes the next free number. When two branches take the same number, the branch merged second renumbers its own unmerged migration. A database that applied the old name applies the new one again.

## Architecture rules

Decisions that bind the product, the interface and the runtime are in `docs/architecture/platform.md`. Code under `service/src/` follows `docs/architecture/decisions.md`. In short:

- Every folder is a component.
- Code files live only in leaf folders.
- Components talk only through a public facade.

## Maintenance

The tests need [uv](https://docs.astral.sh/uv/).

The unit tests never touch the network or a database. They include `service/tests/unit/architecture/test_research_files.py`, which fails when a skill, agent, shared or reference file is longer than 600 words; when a skill or an agent points to a file that does not exist; when `service/agents/` does not hold exactly the fixed list of agents; when a file there is refused by the definitions reader, lists a tool it may not, or names a file path, a git step or a model; when a section key or standard judgment has no brief, or a section key not exactly one writer; when `stock-research` or `stock-verdict` names a tool the service lacks, or an agent; when `stock-verdict` does not open with the owner's principles, or names a report file or a git step; or when a verdict file uses a word its anti-goals exclude. `make test` runs them in parallel.

The Postgres suite (`make test-postgres`) runs the store, the job queue and the migrations against a real Postgres; it empties and rebuilds the database named by `RESEARCH_TEST_DATABASE_URL`, whose name must contain `test`.

`.github/workflows/ci.yml` runs the unit suite and the Postgres suite as two jobs, `unit-tests` and `postgres-tests`, the frontend's `make web-check` and `make web-end-to-end` as `frontend-tests` and `frontend-e2e`, and builds the image, on every pull request, on every push to `main`, once a week and when started by hand; the job `All checks passed` runs on every one and succeeds only when all five did. The unit suite includes `service/tests/unit/architecture/test_layers.py`, which fails when a package imports one it must not, so a pull request that crosses a boundary shows a failed check.

This repository is public, so every job runs on GitHub's machines and it must never use a self-hosted runner: a pull request from a fork would run its code on that machine. A fork's pull request gets no secret, cannot write to the repository or its packages, and never deploys.

The live suite calls the real SEC to confirm it still sends what the service reads, and collects the latest annual report of ten companies, builds their tables and saves the notes of their annual reports. It also collects NIKE's ten-year window and documents, and saves a call transcript PDF from NIKE's investor site. `make test-live` runs it with the settings from `.env`, starting Postgres first; it takes about nine minutes. `service/tests/live/test_agent_runtime.py` runs the real agent runtime instead of the SEC; it needs `CLAUDE_CODE_OAUTH_TOKEN`, draws on the owner's subscription and is skipped without the token.

### Checking that research stays consistent

`tools/check_set/` researches NKE, COST and ADBE, each with the fixed peers of `companies.json`, and compares the outcome with a stored baseline, to show what a changed agent file, model or runtime does to the research. It talks to a stack over HTTP and is not part of the service or its image. From the repository root, on the commit that is deployed:

```bash
PYTHONPATH=tools uv run --project service python -m check_set.run --base-url http://localhost:8321 --confirm
PYTHONPATH=tools uv run --project service python -m check_set.compare .raw/check-set/<file>.json
```

`run` replaces the three companies' sections and judgments and draws on the subscription, up to 25 estimated dollars a company; without `--confirm` it only says so. An agent never adds `--confirm` against a real stack: the run is the owner's. `--company <TICKER>` (repeatable) picks from the three and `--budget <dollars>` changes the budget. The result file in the gitignored `.raw/check-set/` is written after every company.

`compare` lists the judgment levels that changed and the sections that stopped passing, and shows price, duration, tokens and changed agent files. It exits with 0 when no level changed and no section stopped passing, 1 when one did, and 2 when a file cannot be read. The baseline is `tools/check_set/baseline.json`, or the file given with `--baseline`; replace it by copying a result file over it and committing.

### Deploying to TEST

Every push to `main` pushes the image to GHCR as `ghcr.io/<owner>/solidus` and deploys that digest to the TEST VM over Tailscale, in the job `Deploy to TEST`. A run started by hand or by the schedule deploys only on `main`. There is no production job and no rollback. The GHCR package stays private, because the image contains Anthropic's Claude Code program. The server's folders, containers and base path are named `investing-research`.

- `deploy/docker-compose.infrastructure.yml` runs Postgres; `deploy/docker-compose.application.yml` runs `api`, which applies pending migrations before it serves, and `worker`. Each has a memory limit, so the other apps on the host keep theirs. Postgres has 320 MiB and may swap 128 MiB more, and the flags in its `command` keep what it cannot drop well under that.
- The job `Newest agent SDK` moves `claude-agent-sdk` in `uv.lock` to the newest 0.2 release once per run, and the unit and Postgres suites and the image use that lock, so what is tested is what is deployed. A local build uses the committed lock.
- A run scheduled for Sundays 01:17 UTC deploys too, so the models move in a week with no merge. GitHub disables a public repository's schedule after 60 days with no activity.
- `deploy/env/test.env` is the one source of the base path. The workflow refuses to deploy when the variable `TEST_APP_BASE_PATH` differs from it.
- `deploy/scripts/deploy.sh` runs on the host: it starts both, writes the edge route from `deploy/traefik/test.yml.template`, which admits only the addresses of `TEST_OWNER_SOURCE_IPS`, and ends with a health check inside the `api` container. Before the pull it removes this repository's images except the one being deployed and the one that ran before it, and it refuses the deploy, replacing nothing, when under 3 GB is then free where Docker keeps its data.
- The job runs in the environment `test` and reads the secrets `TEST_NODE_HOSTNAME`, `TEST_EDGE_HOSTNAME`, `TEST_OWNER_SOURCE_IPS`, `TEST_SSH_KNOWN_HOSTS`, `TAILSCALE_OAUTH_CLIENT_ID` and `TAILSCALE_OAUTH_SECRET` and the variable `TEST_APP_BASE_PATH`, and fails when one is empty.
- The addresses are secrets so that GitHub masks them in the public logs. It masks a secret only as a whole, so the job first masks each host name, each address and each host key by itself, and `remote-connect` masks the address it resolves. A step that can print another form of one of them masks it first.
- The two secret files the containers read are on the host, written by the host's configuration, which lives outside this repository and also sets the repository's secrets, variables and settings. Only `worker` receives the Claude token. A changed file takes effect at the next deploy. This repository holds no secret.
- A run started by hand takes the input `health_path`.

