# Runtime and settings

What runs where, and every setting. Read it before running the service or changing how it starts.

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
| `RESEARCH_AGENT_MODEL_SMALL`, `_MEDIUM`, `_LARGE` | The model of each tier; the defaults are in `service/src/solidus/app/config.py`, each the newest model of its size that the agent runtime knows. Set an exact model id to hold a tier on that model |
| `RESEARCH_RUN_BUDGET_USD` | The most any run may be given, default `50` |
| `RESEARCH_PARALLEL_STEPS` | How many steps of a run may work at once, default `3`; `deploy/` sets `1` |
| `RESEARCH_RUN_ID_HEADER` | The header a run's tool calls carry, default `X-Research-Run` |
| `RESEARCH_TOOLS_URL` | Where an agent reaches the tools, default `http://127.0.0.1:8321/mcp`; both compose files set it |
| `RESEARCH_AGENTS_DIR` | The agent definitions, default `service/agents`; the image sets its copy |
| `RESEARCH_AGENT_STATE_DIR` | The agent runtime's sessions, default `.raw/agent-state`; both compose files set it |

`compose.yaml` passes neither `APP_BASE_PATH` nor `RESEARCH_AGENT_AUTH`, so the local stack runs with their defaults, and of the agent settings only the token, the tools address and the state folder.

`make setup` writes the five settings from `COMPOSE_PROJECT_NAME` to `RESEARCH_TEST_DATABASE_URL` in a worktree. A main checkout leaves them unset.

The image is `investing-research-platform:local` unless `RESEARCH_IMAGE_TAG` says otherwise. `make up` builds it and starts Postgres, applies the migrations, serves on `127.0.0.1:8321` (or `RESEARCH_API_PORT`) and starts the worker, which takes the load and refresh jobs and the agent runs, and needs `CLAUDE_CODE_OAUTH_TOKEN` in `.env`. Run it again after any change under `service/` or `web/`, to the `Dockerfile` or to `compose.yaml`. `make down` stops the stack and keeps the database; `docker compose down -v` discards the database.

The process that serves the JSON API also serves the tools, at `/mcp` over streamable HTTP. `.mcp.json` names that endpoint on the TEST server, `https://${RESEARCH_TEST_HOST}/investing-research/mcp`, so a session reads and writes the server's data, the same the app shows, and starts nothing on this machine. Set `RESEARCH_TEST_HOST` to the server's host name in the shell that starts Claude Code, not in `.env`, which Claude Code does not read; without it the `research-data` server does not connect. Docker is not needed on the laptop to use the tools. The laptop must be on the tailnet, and be one of the owner's devices that the server admits (see [operations](operations.md#deploying-to-test)). The first time Claude Code sees `.mcp.json`, and again when the file changes, it asks once to approve the `research-data` server.

## Working against the local stack

Start the stack with `make up`, add an entry of the same name in local scope, and start a new session:

```bash
claude mcp add --scope local --transport http research-data http://localhost:8321/mcp
```

Claude Code prefers that entry to the one in `.mcp.json`, and keeps it outside the repository. It holds for every checkout and worktree of this clone until you remove it, which returns new sessions to the server:

```bash
claude mcp remove --scope local research-data
```

In a worktree, use the port `make status` prints in place of `8321`.
