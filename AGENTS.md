# Solidus

A web app and a data service for factual research on US-listed companies. The service stores each company's figures and documents, agents write and check research from them, and returns are projected and judged. A personal project.

## Read what the task needs

| To change or learn | Read |
|---|---|
| Settings, the local stack, the tool server | [`docs/runtime.md`](docs/runtime.md) |
| Collection, loading, fiscal years, breakdowns, tables, cited figures, documents | [`docs/data.md`](docs/data.md) |
| Kinds of run, reviews, agents, quarter updates, questions, the two skills | [`docs/runs.md`](docs/runs.md) |
| Research items, verdict, projections, KPIs, figure addresses, explanations | [`docs/research.md`](docs/research.md) |
| Panels, layout templates, tabs, headlines | [`docs/panels.md`](docs/panels.md) |
| Anything under `web/` | [`docs/frontend.md`](docs/frontend.md) |
| Tests, CI, deploy, the check set | [`docs/operations.md`](docs/operations.md) |
| Code layout rules | [`docs/architecture/decisions.md`](docs/architecture/decisions.md) |
| Product rules a change must not break | [`docs/architecture/platform.md`](docs/architecture/platform.md) |

## Layout

| Path | Contents |
|---|---|
| `service/src/solidus/` | The service, one folder per component (below) |
| `service/tests/` | `unit/`, `postgres/`, `live/`, `port_contracts/`, `fakes/`, `support/` |
| `service/agents/` | The agents the service runs; `service/agents/shared/` holds what they include: briefs, lenses, settling rules, verdict questions, writing guide |
| `web/` | The frontend: `web/src/app/`, `web/src/api/`, `web/src/ui/`, `web/src/explanations/`, `web/src/features/`, `web/src/panels/`, `web/src/pages/`, `web/e2e/` |
| `designs/visual-spec.md` | Every visual value and behaviour |
| `.agents/skills/` | `stock-research`, `stock-verdict` (thin clients of the service), `explaining-financial-concepts`. `.claude/skills/` holds a relative symlink to each; never a second copy |
| `tools/` | Behind `make setup` and `make load`; `tools/check_set/` run by hand |
| `deploy/`, `.github/`, `Dockerfile`, `compose.yaml` | Image, local stack, CI and deploy. `.dockerignore` admits only what the image copies |
| `.mcp.json` | Where Claude Code reaches the tools |
| `Makefile` | Every local command; `make` lists them |

| Component in `service/src/solidus/` | Owns |
|---|---|
| `app/` | Settings, wiring (`service/src/solidus/app/runtime.py`), entry point |
| `kernel/`, `figures/` | Shared types; the arithmetic |
| `sources/`, `storage/` | SEC, price and web; files, Postgres and `service/src/solidus/storage/migrations/` |
| `collection/`, `reports/` | Collecting figures and documents; tables and cited figures |
| `companies/`, `jobs/`, `interfaces/worker/` | Company operations; job queue; worker loop |
| `interfaces/http/`, `interfaces/mcp/`, `interfaces/wire/` | Routes; tools; the text and names they share |
| `runs/`, `run_plans/`, `agent_runtimes/` | Runs; a plan per kind and the engine; the runtime adapter and definition reader |
| `figure_addresses/`, `explanations/`, `kpis/`, `panels/` | As named |
| `research_items/`, `projections/`, `quarter_updates/`, `threads/` | Sections, judgments, verdict; projections; quarter updates; questions |

## Rules

- The repository is public. No address, host name, email, home path, secret or research on a real company in files, commits or pull requests.
- Never commit `.env`. The SEC user agent goes to the SEC and no one else.
- Never set an Anthropic API key beside the subscription token: it would be billed, and the service refuses to start.
- Write only inside this checkout. Never write other repositories or global Git config.
- The service writes only Postgres and the gitignored `.raw/`.
- Only `service/src/solidus/agent_runtimes/claude_sdk/`, `service/src/solidus/app/config.py`, `.env.example` and `deploy/env/` name a model.
- A figure on a page traces to a stored row. No agent types one and the browser computes none.
- Agent work runs only when the owner starts it, and draws on their subscription.
- Every folder is a component. Code lives only in leaf folders. Components import only each other's facade.
- CI runs on GitHub's machines. Never add a self-hosted runner.
- A push to `main` deploys to the TEST server.

## Working on the code

| Step | Command |
|---|---|
| New worktree: write `.env`, copy the SEC cache | `make setup` |
| New clone instead | copy `.env.example` to `.env` and fill it in |
| Unit tests (no network, no database) | `make test`, or `make test T=service/tests/unit/<path>` |
| After touching storage, jobs or a migration | `make test-postgres` (empties the test database) |
| Build and start the stack | `make up`, `make status`, `make down` |
| Load and look | `make load TICKER=NKE`, `make sql Q="select ..."`, `make logs` |
| Frontend | `make web-install`, `make web-dev`, `make web-check`, `make web-end-to-end` |
| What CI runs | `make check` |

- Run `make up` again after changing `service/`, `web/`, `Dockerfile` or `compose.yaml`.
- Each worktree has its own containers, database, image tag, ports and test database, so stacks run side by side.
- A session's tools use the TEST server unless pointed at a local stack, so they do not try your change: see [`docs/runtime.md`](docs/runtime.md#working-against-the-local-stack).
- After a change to a route or its answer, run `pnpm --dir web generate-api-types`.
- A migration takes the next free number. Of two branches with the same number, the one merged second renumbers its own; a database that applied the old name applies the new one again.

## Recipes

Paths without a folder are in `service/src/solidus/`. Each ends with `make check`.

### 1. An operation with its route and tool

1. `<component>/ports/operations.py` and `<component>/usecases/`: the operation and its use case.
2. `service/src/solidus/interfaces/wire/descriptions.py`: the text route and tool share.
3. `interfaces/http/<area>_routes.py`: the route, its function named like the operation.
4. `interfaces/mcp/<area>_tools.py`: the tool, same name and arguments, with its scope: `READS`, `writes("<parameter naming the company>")`, `OWNER_ONLY` or `FROM_A_RUN`. From a run, a tool writes only to the run's company and its linked peers.
5. A new kind of error: `service/src/solidus/interfaces/http/answers.py`, `service/src/solidus/interfaces/mcp/answers.py`.
6. A tool with no route: `TOOL_ONLY` in `service/src/solidus/interfaces/wire/tool_names.py`.
7. A new component or area: `service/src/solidus/interfaces/wire/operations.py`, `service/src/solidus/interfaces/http/app.py`, `service/src/solidus/interfaces/mcp/server.py`, `service/src/solidus/app/runtime.py`.
8. Tests: `service/tests/fakes/operations.py`, `service/tests/fakes/tool_scopes.py`, `service/tests/unit/architecture/test_route_tool_parity.py` (count and `OPERATION_MODULES`), `service/tests/unit/architecture/test_layers.py` (a new allowed import), `service/tests/unit/interfaces/http/test_http_api.py`, `service/tests/unit/interfaces/mcp/test_mcp_server.py`, `service/tests/unit/interfaces/wire/test_descriptions.py`.
9. The tool table below.

### 2. A panel type

1. `service/src/solidus/panels/usecases/panel_rules.py`: its name, what it takes and its sizes. Add the same name to `PanelType` in `service/src/solidus/panels/ports/descriptions.py` and to `CHARTS` for chart definitions.
2. `service/src/solidus/panels/usecases/validation.py`: what is refused.
3. `service/src/solidus/panels/usecases/panel_data.py`, and `service/src/solidus/panels/usecases/headline.py` if it leads with another series, `service/src/solidus/panels/usecases/basis.py` if its periods do not follow its series.
4. `service/src/solidus/interfaces/wire/descriptions.py`: the list of types.
5. `service/src/solidus/explanations/usecases/term_entries.py`: its `panel_type` entry. Update `TERM_KEYS` in `service/tests/unit/explanations/usecases/test_entries.py`.
6. In `web/src/panels/<type>/` (hyphenated, e.g. `bar-line/`), take `PanelProps` for Trend and All data. Pass `rowMarkers` and `rowActions` to any table of rows. The frame draws Glance. If the answer adds a data field, handle it in `web/src/panels/frame/Glance.tsx` and the type's emptiness check.
7. Add the type to `KINDS` in `web/src/panels/registry.ts` with `component`, `plot` and `skeleton`. Override `isEmpty` only if the usual check misses the new data. A chart uses `useChart` and `ChartPanel`. Add a new mark to `Shape` in `web/src/panels/chart/drawn.ts` and `SHAPES` in `web/src/panels/chart/shapes.tsx`. Choose the label anchor. Only `column` receives `stacked`. A `point` uses its own height. See [the frontend guide](docs/frontend.md).
8. Regenerate the API types. A missing registry entry then fails type-checking. Update the list of accepted types in the refusal in `service/tests/unit/panels/usecases/test_panels.py`. Test the service in `service/tests/unit/panels/`, the component beside its source and the shared fallback in `web/src/panels/registry.test.ts`.
9. A panel on every company's page: `service/src/solidus/panels/usecases/standard_panels.py`.

### 3. A kind of run

1. `service/src/solidus/run_plans/plans/<kind>.py`: a plan with `kind`, `default_budget_usd`, `refusals`, `steps`, `result` (`service/src/solidus/run_plans/ports/plan.py`). Reuse `review_steps` for review rounds.
2. Export it in `service/src/solidus/run_plans/plans/facade.py`.
3. Add it to `build_run_plans` in `service/src/solidus/app/runtime.py`.
4. `service/src/solidus/interfaces/wire/descriptions.py`: what its request takes.
5. `service/agents/company-assistant.md` names the kind, or a test fails.
6. A new event kind: `LOG_KINDS` or `CHANGE_KINDS` in `web/src/api/runs.ts`, or the app drops it.
7. The app: a button that opens `StartRunDialog` (`web/src/features/runs/`). Regenerate the API types.
8. Tests in `service/tests/unit/run_plans/plans/`.

### 4. A source of figures

1. `service/src/solidus/kernel/figures.py`: `FigureSourceName`.
2. A class that fits `service/src/solidus/figure_addresses/ports/figure_source.py`, in the owning component's `usecases/`.
3. Add it to `store_figure_sources` (`service/src/solidus/figure_addresses/usecases/store_sources.py`), or to `reported_figure_sources` or `figure_sources` in `service/src/solidus/app/runtime.py`. A projection may not take a base value from a projected source.
4. `service/src/solidus/explanations/usecases/term_entries.py`: its `source` entry.
5. A company depth or a waiting line from it: a `CompanySignSource`, listed in `build_domain_ports`.
6. Regenerate the API types.

### 5. An agent definition

1. `service/agents/<name>.md`: front matter `name`, `description`, `tools`, `tier` (`small`, `medium`, `large`), `effort` (`low`, `medium`, `high`), `web_search`; then the instructions. An `@include` line inserts a file of `service/agents/shared/`.
2. Service tools only, at most twelve (`company-assistant` alone may list more); at most 600 words; no model, file path or git step.
3. A writer of sections has a `Sections you write:` line; each key has one writer.
4. Its input is lines: `Company:`, `Task:`, then `Sections:` or `Target:`.
5. `service/tests/unit/architecture/test_research_files.py`: `SERVICE_AGENT_NAMES` and its tools, tier, effort and web search.
6. A plan that runs it (recipe 3), or a `single_agent` run.

### 6. A stored port

1. A `Protocol` in `<component>/ports/<name>_store.py`, exported by the ports facade.
2. A migration with the next number in `service/src/solidus/storage/migrations/`.
3. `service/src/solidus/storage/postgres/<name>_store.py`, exported by `service/src/solidus/storage/postgres/facade.py`.
4. A fake in `service/tests/fakes/<name>_store.py`, exported by `service/tests/fakes/__init__.py`.
5. One contract, `service/tests/port_contracts/<name>_store.py`, run by `service/tests/unit/port_contracts/test_<name>_store.py` and `service/tests/postgres/test_<name>_store.py`.
6. Build it in `service/src/solidus/app/runtime.py`. A component that reads figures while holding a connection gets its own pool.
7. `service/tests/unit/architecture/test_layers.py` for a new component.

### 7. A second agent runtime

1. `agent_runtimes/<name>/`: an `AgentRunner` (`service/src/solidus/runs/ports/agent.py`) with a facade. It offers only the task's tools, sends the run header, keeps the budget and reports usage.
2. `service/src/solidus/app/config.py`: add it to `AGENT_RUNTIMES`, with its model names and sign-in checks.
3. `service/src/solidus/app/runtime.py`: `build_run_engine` builds the runner `agent_runtime()` names.
4. `service/tests/unit/architecture/test_layers.py`: the leaf and what it may import.
5. Run `service/tests/port_contracts/agent_runner.py` against it from `service/tests/unit/port_contracts/`.
6. Its package in `service/pyproject.toml`, its settings in `.env.example`, `compose.yaml` and `deploy/`.

## Tools

The `research-data` server is the running service. 75 tools, none taking a `subject`. A tool runs the same operation as its route and returns the same answer. `{c}` is `/api/companies/{ticker}`. Collecting tools return a receipt, never the data: read it back with `read_data`. `GET /api/health` and `GET /api/runs/{run_id}/events/stream` have no tool.

| Tool | Does | Route |
|---|---|---|
| `collect_company` | Collect the SEC financial statements | `POST {c}/collect` |
| `collect_documents` | Save filings, releases, proxy and insider trades as text | `POST {c}/documents/collect` |
| `collect_price` | Store the latest price and split history | `POST {c}/price/collect` |
| `read_statement_as_filed` | One statement line by line, as filed | `GET {c}/statements/{statement}/{fiscal_year}/as-filed` |
| `read_gap_sources` | Group stored sources for unresolved lines and revenue breakdowns | `GET {c}/gap-sources/{group}` |
| `propose_mapping` | Test and save a source for a line item | `POST {c}/mappings` |
| `resolve_gap` | Verify an annual filing citation and resolve a gap | `POST {c}/gap-resolutions` |
| `declare_not_reported` | Declare an income or cash-flow line unreported | `POST {c}/not-reported` |
| `declare_no_breakdown` | Declare no revenue breakdown of a kind | `POST {c}/no-breakdown` |
| `record_text_figure` | Record a figure quoted from a saved document | `POST {c}/text-figures` |
| `read_data` | Rows of one database table | `GET /api/tables/{table}` |
| `propose_breakdown` | Test and save a revenue breakdown | `POST {c}/breakdowns` |
| `read_table` | One table of figures as Markdown | `GET {c}/report-tables/{table}` |
| `save_web_document` | Save a company's web page or PDF as text | `POST {c}/web-documents` |
| `list_companies` | Every known company | `GET /api/companies` |
| `search_companies` | Search the SEC's company list | `GET /api/companies/search` |
| `request_load` | Queue a company's load | `POST {c}/load` |
| `request_refresh` | Queue a new collection | `POST {c}/refresh` |
| `open_company` | Status; queues a refresh when data is old | `GET {c}` |
| `set_favourite` | Mark or unmark a favourite | `PUT {c}/favourite` |
| `add_peer` | Link a peer and queue its load | `PUT {c}/peers/{peer}` |
| `remove_peer` | Remove a peer link | `DELETE {c}/peers/{peer}` |
| `job` | One job's status and error | `GET /api/jobs/{id}` |
| `list_figures` | Every figure's address, label and unit | `GET {c}/figures` |
| `resolve_figure` | One figure's values by address | `POST /api/figures/resolve` |
| `explain_figure` | What a figure means and where it sits | `GET {c}/figures/explain` |
| `list_explanations` | Stored explanations of one kind | `GET /api/explanations` |
| `company_layout` | A company's page: template and panels | `GET {c}/layout` |
| `list_panel_lines` | Names of shown panels, series and rows | `GET {c}/layout/lines` |
| `panel_data` | One panel's computed data | `GET {c}/panels/{id}/data` |
| `arrange_layout` | Order, levels, titles and hidden panels (not from a run) | `PUT {c}/layout` |
| `save_panel` | Save a company panel by key | `POST {c}/panels` |
| `replace_panel` | Replace one panel by id | `PUT {c}/panels/{id}` |
| `remove_panel` | Remove one panel by id | `DELETE {c}/panels/{id}` |
| `list_layout_templates` | The layout templates | `GET /api/layout-templates` |
| `layout_template` | One template and its panels | `GET /api/layout-templates/{id}` |
| `create_layout_template` | New template, empty or copied (not from a run) | `POST /api/layout-templates` |
| `update_layout_template` | Rename, set default, arrange (not from a run) | `PUT /api/layout-templates/{id}` |
| `delete_layout_template` | Delete a template (not from a run) | `DELETE /api/layout-templates/{id}` |
| `choose_layout_template` | Set the template a company follows (not from a run) | `PUT {c}/layout-template` |
| `save_layout_as_template` | Save a page as a template (not from a run) | `POST {c}/layout/save-as-template` |
| `save_section` | Save and check a research section | `PUT {c}/sections` |
| `save_judgment` | Save and check a judgment | `PUT {c}/judgments` |
| `confirm_judgment` | Restamp a judgment that still holds | `POST {c}/judgments/confirm` |
| `read_research` | Every research item and its state | `GET {c}/research` |
| `read_research_item` | One item with sources and findings | `GET {c}/research/item` |
| `save_verdict` | Save the verdict from two judgments | `PUT {c}/verdict` |
| `read_verdict` | The verdict with current returns | `GET {c}/verdict` |
| `list_documents` | A company's saved documents | `GET {c}/documents` |
| `search_documents` | Find a phrase in them | `GET {c}/documents/search` |
| `read_document` | Numbered lines of one document | `GET {c}/documents/lines` |
| `save_projection_tree` | Store the projection tree and case values | `PUT {c}/projection` |
| `set_projection_values` | Change one case and recalculate | `PUT {c}/projection/cases/{case}/values` |
| `set_projection_reasoning` | Set lens, rationale and bases | `PUT {c}/projection/reasoning` |
| `settle_projection` | Mark the projection settled by the owner | `POST {c}/projection/settle` |
| `read_projection` | Tree, three cases and state | `GET {c}/projection` |
| `read_projection_tracking` | Whether assumptions are on track | `GET {c}/projection/tracking` |
| `list_projections` | All projections with returns and status | `GET /api/projections` |
| `start_run` | Queue agent work on a company | `POST /api/runs` |
| `run` | One run: status, result, usage | `GET /api/runs/{run_id}` |
| `list_runs` | Runs, newest first | `GET /api/runs` |
| `list_run_kinds` | Kinds of run and their budgets | `GET /api/run-kinds` |
| `run_events` | What a run did, as numbered events | `GET /api/runs/{run_id}/events` |
| `cancel_run` | Cancel a run (not from a run) | `POST /api/runs/{run_id}/cancel` |
| `continue_run` | Continue an ended run (not from a run) | `POST /api/runs/{run_id}/continue` |
| `report_findings` | A reviewer records findings (only inside a run) | none |
| `define_kpi` | Define a company KPI | `PUT {c}/kpis/{name}` |
| `record_kpi_value` | Store a KPI value after checking the quote | `POST {c}/kpis/{name}/values` |
| `list_kpis` | KPIs with latest and waiting period | `GET {c}/kpis` |
| `read_usage` | Tokens and price per run, company and kind | `GET /api/usage` |
| `preview_quarter_update` | What a quarter update would renew | `GET {c}/quarter-update` |
| `read_kpis_by_rule` | Read waiting KPIs from table rows, no agent | `POST {c}/kpis/read-by-rule` |
| `send_message` | Ask a question (not from a run) | `POST {c}/thread` |
| `retry_message` | Retry a failed reply (not from a run) | `POST {c}/thread/{message_id}/retry` |
| `thread` | A company's questions and replies | `GET {c}/thread` |
