# Solidus

Factual research on US-listed companies, as a web app. A personal project: built for one person's own use, on their own machines.

For each company, the service stores its figures from its filings with the SEC and the text of its documents. Agents write plain-language research from them and check it, and every figure traces to the database or to a saved document. A company's next five years are projected and tracked against what it reports, and a verdict says whether it is investable.

It has no login. Do not expose it to the internet.

## Run it locally

You need Docker with Compose, `make`, `python3`, `curl`, and for the agents a Claude subscription.

1. `cp .env.example .env`
2. In `.env`, set `SR_SEC_USER_AGENT` to your name and email: the SEC asks every visitor to identify itself, and nothing else receives it.
3. In `.env`, set `CLAUDE_CODE_OAUTH_TOKEN` to the token `claude setup-token` prints. The worker does not start without it.
4. `make up` builds the image and starts Postgres, the app and the worker.
5. Open <http://localhost:8321>, or check `curl http://localhost:8321/api/health`.

`make down` stops everything and keeps the database. `make logs` shows recent logs. To use another port, set `RESEARCH_API_PORT` (and `RESEARCH_POSTGRES_PORT`) in `.env`.

## Do things

Loading and refreshing a company start no agent. Research, projections, verdicts, quarter updates and questions do, and they draw on your subscription. Each run has a budget in estimated dollars.

In the commands below, `$API` is `http://localhost:8321/api`:

```bash
API=http://localhost:8321/api
```

| To | In the app | In the terminal |
|---|---|---|
| Find a company | "Add a company" on the home page, then "Search SEC companies" | `curl "$API/companies/search?query=nike"` |
| Load it | "Load" on the search result | `make load TICKER=NKE` |
| See what is stored | the home page; filter by name, depth or "Needs attention" | `curl $API/companies` and `curl $API/companies/NKE` |
| Refresh its data | "Refresh" on the company page | `curl -X POST $API/companies/NKE/refresh` |
| Mark a favourite | the star beside its ticker | `curl -X PUT $API/companies/NKE/favourite -H 'content-type: application/json' -d '{"favourite": true}'` |
| Add a peer | "Edit peers", then "Find a peer" | `curl -X PUT $API/companies/NKE/peers/LULU` |
| Close gaps in the figures | "Close gaps" on the company page | a `close_gaps` run |
| Research it | "Research this company" | a `research` run |
| Project its next five years | "Propose a projection" | a `propose_projection` run |
| Settle the assumptions | edit the cells, or "Settle it by asking" | ask, as below |
| Judge it, once its projection is settled | "Get the verdict" on the projection page | a `verdict` run |
| Judge one statement, line or panel | "Judge this" | a `judgment` run |
| Update it for a new quarter | the update button on the company page, then "Start the update" | a `quarter_update` run |
| Ask a question | the box on the Overview tab; "Ask a follow-up to this question" | `curl -X POST $API/companies/NKE/thread -H 'content-type: application/json' -d '{"text": "What drove gross margin?"}'` |
| Ask for a new chart or table | ask for it as a question | the same |
| Arrange a page | "Arrange" on the company page; "Done" saves | the `arrange_layout` tool |
| Reuse an arrangement | "Save this page as a template" on the arrange page | the layout template tools |
| Stop or continue a run | "Stop run", "Continue run" | `curl -X POST $API/runs/<id>/cancel` or `.../continue` |
| See what runs cost | "Runs", then "Usage" | `curl $API/usage` |

A run started from the terminal:

```bash
curl -X POST $API/runs -H 'content-type: application/json' \
  -d '{"kind": "research", "company": "NKE", "request": {}}'
curl $API/runs/<id>
```

A further budget for a run that ended at its budget is `{"budget_usd": 10}` on `continue`. While the stack is up, <http://localhost:8321/docs> lists every operation.

## Use it from Claude Code

The service also serves its operations as tools. With the stack up, add it and start a new session in this folder:

```bash
claude mcp add --scope local --transport http research-data http://localhost:8321/mcp
```

Then:

- `/stock-research NKE` researches a company, or updates one already researched. `/stock-research NKE against LULU and DECK` names the peers.
- `/stock-verdict NKE` takes a researched company to a projection and a verdict.
- A plain question about a loaded company is answered from what is stored.

## Run the tests

You need [uv](https://docs.astral.sh/uv/), Docker, and Node 26 for the frontend.

| Command | Runs |
|---|---|
| `make test` | The unit tests; no network, no database |
| `make test-postgres` | The database tests; empties the test database |
| `make web-install`, then `make web-check` | Lint, types, tests and build of the frontend |
| `make web-end-to-end` | The browser tests |
| `make check` | All four, as CI does; run `make web-install` first |

## Back up and restore

Two things cannot be collected again for free: the database, and the saved documents under `.raw/documents/`. The SEC cache can be.

Back up the local stack:

```bash
mkdir -p .raw/backup
docker compose exec -T postgres pg_dump -Fc -U research research > .raw/backup/db.dump
tar -czf .raw/backup/documents.tar.gz -C .raw documents
```

Copy `.raw/backup/` somewhere else. To restore into this checkout's stack:

```bash
docker compose stop research-data worker
docker compose exec -T postgres pg_restore --clean --if-exists --exit-on-error --single-transaction \
  -U research -d research < .raw/backup/db.dump
tar -xzf .raw/backup/documents.tar.gz -C .raw
docker compose up -d
```

The TEST server takes a nightly [restic](https://restic.net) snapshot tagged `nightly`, holding a `pg_dump -Fc` file named `db.dump` and the saved documents. Its repository and password are in the host's configuration, outside this repository. On a machine that has them:

```bash
restic restore latest --tag nightly --verify --target <empty folder>
```

Then restore `db.dump` with the `pg_restore` line above into a new, empty database and check it there first. Restoring over the server's live database has not been tried; stop `api` and `worker` before doing so.

## Where things live

| Path | Contents |
|---|---|
| `service/` | The data service: collects the figures, stores the research, runs the agents |
| `service/agents/` | The agents that collect, write, judge and check |
| `web/` | The app's frontend |
| `designs/` | The visual specification |
| `.agents/skills/` | The Claude Code skills that start and follow the work |
| `docs/` | The manual by topic |
| `deploy/`, `.github/` | CI and the deploy to the author's server |

`make` lists every command. Read [the project principles](AGENTS.md) and [the developer guide](docs/development.md) before changing the code.
