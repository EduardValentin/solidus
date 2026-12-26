# Solidus

Factual research on US-listed companies, as a web app. It is a personal project: built for one person's own use, on their own machines.

For each company, the service keeps a database of its figures, taken from its filings with the SEC, and the text of its documents. Agents write plain-language research from them and check it, and every figure can be traced to the database or to a saved document. On top of that a company's next five years are projected and tracked against what it reports, and a verdict says whether it is investable.

It has no login and is not meant to be exposed to the internet.

## Run it locally

You need:

- Docker, with Compose
- `make`
- a Claude subscription, for the agents: the token `claude setup-token` creates

Then, from the repository root:

1. Copy `.env.example` to `.env`. Put your name and email in `SR_SEC_USER_AGENT`, because the SEC asks every visitor to identify itself and nothing else receives it, and your token in `CLAUDE_CODE_OAUTH_TOKEN`. `.env` is never committed.
2. `make up` builds the image and starts Postgres, the app and the worker. Open <http://localhost:8321>.
3. `make load TICKER=NKE` loads a company's statements, documents and price.
4. `make down` stops everything and keeps the database.

Loading a company starts no agent. Research, projections and verdicts do, and they draw on your subscription.

## Use it from Claude Code

The service also serves its operations as tools. With the stack up, add it and start a new session in this folder:

```bash
claude mcp add --scope local --transport http research-data http://localhost:8321/mcp
```

Then `/stock-research NKE` researches a company, `/stock-verdict NKE` takes a researched one to a projection and a verdict, and a plain question about a loaded company is answered from what is stored.

## Where things live

| Path | Contents |
|---|---|
| `service/` | The data service: collects the figures, stores the research and runs the agents |
| `service/agents/` | The agents the service runs: they collect, write, judge and check |
| `web/` | The app's frontend |
| `designs/` | The visual specification |
| `.agents/skills/` | The Claude Code skills that start and follow the work |
| `deploy/`, `.github/` | CI and the deploy to the author's server |

## Working on the code

The tests need [uv](https://docs.astral.sh/uv/). `make` lists every command, and `make check` runs what CI runs. [`AGENTS.md`](AGENTS.md) is the manual: layout, runtime, the data service, the frontend and maintenance.
