# Tests, CI and deploying

Read it before changing CI, the deploy or the checks.

## Tests

The tests need [uv](https://docs.astral.sh/uv/).

The unit tests never touch the network or a database. They include `service/tests/unit/architecture/test_tracked_files.py`, which fails when a tracked file names something of an earlier flow or, outside `service/src/solidus/agent_runtimes/claude_sdk/`, `service/src/solidus/app/config.py`, `.env.example` and `deploy/env/`, a model; `service/tests/unit/architecture/test_documents.py`, which holds the word limit, the tool table and the paths of `AGENTS.md`, `README.md` and `docs/`; and `service/tests/unit/architecture/test_research_files.py`, which fails when a skill, agent, shared or reference file is longer than 600 words; when a skill or an agent points to a file that does not exist; when `service/agents/` does not hold exactly the fixed list of agents; when a file there is refused by the definitions reader, lists a tool it may not, or names a file path or a git step; when a section key or standard judgment has no brief, or a section key not exactly one writer; when `stock-research` or `stock-verdict` names a tool the service lacks, or an agent; when `stock-verdict` does not open with the owner's principles, or names a report file or a git step; or when a verdict file uses a word its anti-goals exclude. `make test` runs them in parallel.

The Postgres suite (`make test-postgres`) runs the store, the job queue and the migrations against a real Postgres; it empties and rebuilds the database named by `RESEARCH_TEST_DATABASE_URL`, whose name must contain `test`.

`.github/workflows/ci.yml` runs the unit suite and the Postgres suite as two jobs, `unit-tests` and `postgres-tests`, the frontend's `make web-check` and `make web-end-to-end` as `frontend-tests` and `frontend-e2e`, and builds the image, on every pull request, on every push to `main`, once a week and when started by hand; the job `All checks passed` runs on every one and succeeds only when all five did. The unit suite includes `service/tests/unit/architecture/test_layers.py`, which fails when a package imports one it must not, so a pull request that crosses a boundary shows a failed check.

This repository is public, so every job runs on GitHub's machines and it must never use a self-hosted runner: a pull request from a fork would run its code on that machine. A fork's pull request gets no secret, cannot write to the repository or its packages, and never deploys.

The live suite calls the real SEC to confirm it still sends what the service reads, and collects the latest annual report of ten companies, builds their tables and saves the notes of their annual reports. It also collects NIKE's ten-year window and documents, and saves a call transcript PDF from NIKE's investor site. `make test-live` runs it with the settings from `.env`, starting Postgres first; it takes about nine minutes. `service/tests/live/test_agent_runtime.py` runs the real agent runtime instead of the SEC; it needs `CLAUDE_CODE_OAUTH_TOKEN`, draws on the owner's subscription and is skipped without the token.

## Comparing collection rules

Use a local database with unchanged corrections and the same SEC cache for both runs. Set `SR_SEC_USER_AGENT` and `RESEARCH_DATABASE_URL` for that stack. From the repository root, capture a baseline before changing the rules, then repeat with the same space-separated tickers.

```sh
PYTHONPATH=service/src uv run --project service python tools/collection_coverage.py $TICKERS > .raw/before.json
PYTHONPATH=service/src uv run --project service python tools/collection_coverage.py $TICKERS --baseline .raw/before.json > .raw/after.json
```

This reads the database without saving results or running an agent. The comparison exits with a failure if filings change, a populated annual value or metric changes or disappears, a breakdown is lost or a new check fails. Inspect the status changes separately to distinguish additional figures from newly established absences. Keep snapshots in the ignored cache.

## Checking that research stays consistent

`tools/check_set/` researches NKE, COST and ADBE, each with the fixed peers of `tools/check_set/companies.json`, and compares the outcome with a stored baseline, to show what a changed agent file, model or runtime does to the research. It talks to a stack over HTTP and is not part of the service or its image. From the repository root, on the commit that is deployed:

```bash
PYTHONPATH=tools uv run --project service python -m check_set.run --base-url http://localhost:8321 --confirm
PYTHONPATH=tools uv run --project service python -m check_set.compare .raw/check-set/<file>.json
```

`run` replaces the three companies' sections and judgments and draws on the subscription, up to 25 estimated dollars a company; without `--confirm` it only says so. An agent never adds `--confirm` against a real stack: the run is the owner's. `--company <TICKER>` (repeatable) picks from the three and `--budget <dollars>` changes the budget. The result file in the gitignored `.raw/check-set/` is written after every company.

`compare` lists the judgment levels that changed and the sections that stopped passing, and shows price, duration, tokens and changed agent files. It exits with 0 when no level changed and no section stopped passing, 1 when one did, and 2 when a file cannot be read. The baseline is the file in `tools/check_set/` named baseline.json, or the one given with `--baseline`; none is committed until you copy a result file there and commit it.

## Deploying to TEST

Every push to `main` pushes the image to GHCR as `ghcr.io/<owner>/solidus` and deploys that digest to the TEST VM over Tailscale, in the job `Deploy to TEST`. A run started by hand or by the schedule deploys only on `main`. There is no production job and no rollback. The GHCR package stays private, because the image contains Anthropic's Claude Code program. The server's folders, containers and base path are named `investing-research`.

- `deploy/docker-compose.infrastructure.yml` runs Postgres; `deploy/docker-compose.application.yml` runs `api`, which applies pending migrations before it serves, and `worker`. Each has a memory limit, so the other apps on the host keep theirs. Postgres has 320 MiB and may swap 128 MiB more, and the flags in its `command` keep what it cannot drop well under that.
- The job `Newest agent SDK` moves `claude-agent-sdk` in `service/uv.lock` to the newest 0.2 release once per run, and the unit and Postgres suites and the image use that lock, so what is tested is what is deployed. A local build uses the committed lock.
- A run scheduled for Sundays 01:17 UTC deploys too, so the models move in a week with no merge. GitHub disables a public repository's schedule after 60 days with no activity.
- `deploy/env/test.env` is the one source of the base path. The workflow refuses to deploy when the variable `TEST_APP_BASE_PATH` differs from it.
- `deploy/scripts/deploy.sh` runs on the host: it starts both, refusing to start the app while the proxy network it joins is missing, which the host's edge stack creates, writes the edge route from `deploy/traefik/test.yml.template`, which admits only the addresses of `TEST_OWNER_SOURCE_IPS`, and ends with a health check inside the `api` container. Before the pull it removes this repository's images except the one being deployed and the one that ran before it, and it refuses the deploy, replacing nothing, when under 3 GB is then free where Docker keeps its data.
- The job runs in the environment `test` and reads the secrets `TEST_NODE_HOSTNAME`, `TEST_EDGE_HOSTNAME`, `TEST_OWNER_SOURCE_IPS`, `TEST_SSH_KNOWN_HOSTS`, `TAILSCALE_OAUTH_CLIENT_ID` and `TAILSCALE_OAUTH_SECRET` and the variable `TEST_APP_BASE_PATH`, and fails when one is empty.
- The addresses are secrets so that GitHub masks them in the public logs. It masks a secret only as a whole, so the job first masks each host name, each address and each host key by itself, and `remote-connect` masks the address it resolves. A step that can print another form of one of them masks it first.
- The two secret files the containers read are on the host, written by the host's configuration, which lives outside this repository and also sets the repository's secrets, variables and settings. Only `worker` receives the Claude token. A changed file takes effect at the next deploy. This repository holds no secret.
- A run started by hand takes the input `health_path`.
