# Agent runs, research and questions

Read it before changing a kind of run, a review, an agent, a quarter update or the questions page.

## The skills

`/stock-research` and `/stock-verdict` are thin clients of the service: they start the work, relay it and write nothing themselves.

| To | Do |
|---|---|
| Research a company, or update its research | `/stock-research NKE`, or `/stock-research NKE against LULU and DECK` to name the peers. A company with no research, or an explicit request for a full new run, calls `start_run` with kind `research`; a researched one gets `preview_quarter_update` and, when an update is offered, a `quarter_update` run with everything selected. It follows the run with `run` |
| Judge a researched company | `/stock-verdict NKE` (see [the verdict run](#the-verdict-run)) |
| Ask a question | Ask about a company. It calls `send_message` and reads the reply with `thread` |
| Settle a projection | Ask in the same way: the reply changes or settles it on the owner's word (see [stored projections](research.md#stored-projections)) |
| Stop or continue a run | It calls `cancel_run` or `continue_run` |

A run of kind `research` saves the company's sections and its nine standard judgments as research items; a run of kind `judgment` saves one (see [agent runs](#agent-runs)). A research agent can also be run alone, as a `single_agent` run.

## The verdict run

`/stock-verdict NKE` needs a researched company; for one that is not loaded or not researched it prints one line that says how to fix it, and starts nothing.

1. With no projection, or when the owner asks for a new one, it runs `propose_projection` and prints each step, then the lens, the rationale, each case's yearly return and the warnings.
2. The owner settles the projection in the company's history: the skill sends their words unchanged with `send_message`, the later messages as follow-ups of the first, and prints each reply. It changes and settles nothing itself.
3. Once the projection is `settled` it runs `verdict` and prints the conclusion, the two judgments, the three returns and the findings left.

The verdict concludes `investable` or `uninvestable`, from a judgment on the business fundamentals and a judgment on management; either failing makes the company uninvestable. The projected returns inform the reader and never change the conclusion. The owner's principles are in `.agents/skills/stock-verdict/SKILL.md`, and the ten questions in `service/agents/shared/verdict-questions.md`.

## Agent runs

`start_run` stores a run as `queued` and queues one `agent_run` job. The worker has two lanes: one loads and refreshes companies, the other works one run at a time. A run works in steps from the plan of its kind, and `run` shows them. `single_agent` is one agent of `service/agents/` with its input. `close_gaps`, with an empty request, runs `data-collector` for the company and each loaded linked peer that has a gap, then states what was closed and what is left. `read_kpis`, with an empty request, reads a company's waiting KPIs by rule, runs `kpi-reader` only for those still waiting, then names what is still missing. `research`, `judgment`, `propose_projection` and `verdict` are below, and `quarter_update` is under [quarter updates](#quarter-updates). The steps of a run share its budget, and an agent may correct its work after a review at most twice. `continue_run` keeps the results of the steps that are done and takes a further amount as `budget_usd`, which a run that ended at its budget needs. Follow a run with `run` and `run_events`, or the stream, which sends each event with its number as `id`, resumes after `Last-Event-ID` or `after`, and sends `event: end`. The stream names each event by its kind, and the app listens by name: a new kind goes into `LOG_KINDS` or `CHANGE_KINDS` of `web/src/api/runs.ts`, or the app drops it.

**Review rounds.** A text is reviewed, fixed at most twice and reviewed after each fix. `prose-reviewer` reads it first, then once more, in the same conversation and handed its first points, judging only those and new text; only `fact-checker` reads after the second fix. A prose finding never withholds: the points of the last prose review are kept on the item as `fields.open_points`, change no state and are counted in the run's result. A finding of `fact-checker`, which also reports what the service's own check found, left after the second fix is withheld, then cut (step `cut.<subject>`): the writer deletes the statement it names, or adds the source the finding gives where it says only that a true claim names none, repairs only what depended on a deletion (a lost noun, a bold topic, a count, a link between items) and adds no new fact or figure; the section passes when the service's check accepts the save. The step `close.<subject>` releases what no such finding names, as far as the service's check allows.

`research` takes `{}` or `{"peers": ["LULU", "DECK"]}`, at most four, with a default budget of 25 estimated dollars. The service links the named peers, or keeps those already linked; with neither, `competitor-analyst` picks them. It waits for their loads and runs the steps of `close_gaps`; no writer or judge starts before that ends. Then one step writes each subject: `calls.<quarter>` for the latest eight quarters, `business`, `competitors`, `call_trends` once every call is settled, and `management` once the trends are. `prose-reviewer` and `fact-checker` review each subject (see "Review rounds"). `judgment-analyst` writes the nine standard judgments, `guidance_against_results` after the trends. The result names the peers and counts what passed, what was withheld, the open prose points and the judgments asked for, and names what was cut. `peers.load` fails when a peer cannot be loaded or is still loading after 30 minutes; load it, then continue the run.

`judgment` takes `{"target": "<target>"}` and writes that one judgment, with a default budget of 2 estimated dollars.

`propose_projection` takes `{}`, with a default budget of 5 estimated dollars, and is refused unless the company's depth is `researched` or `projected`. `projection-analyst` saves a tree, the three cases, the lens, the rationale and every basis, as an update when a projection is stored. The service then checks the proposal (`service/src/solidus/projections/usecases/proposal.py`): it needs every case valued, a lens, a rationale, a basis for every assumption, a `revenue` computed by a formula and at least one assumption tracked against a reported figure. Problems go back to the analyst once, all together; the step `confirm` fails the run with those that remain. A proposed projection is not settled.

`verdict` takes `{}`, with a default budget of 5 estimated dollars, and is refused unless the company has a passed research item besides the verdict and its projection's state is `settled`. `verdict-analyst` answers the ten questions, decides the two judgments and calls `save_verdict`; `prose-reviewer` and `fact-checker` review the text (see "Review rounds"). A finding of the fact-checker left after the second fix is named in the result, and the verdict is never cut or withheld for it. The step `confirm` fails the run when no verdict is stored.

An agent is offered only the tools its definition names, and may write only to the run's company and its linked peers. A run ends `completed`, `failed`, `cancelled` or `budget_reached`; a worker restart ends it `failed` with "interrupted by a restart". Its usage is tokens per model and a price estimated at API list prices. A run draws on the owner's subscription. A tier names a model family; the runtime, the Claude Code release inside `claude-agent-sdk`, picks the newest model of it that it knows, and usage names the exact model that answered.

`read_usage` lists runs newest first, 50 unless `limit` says otherwise and at most 100, filtered by `company`. Its totals, over all runs, per company and per kind of work, cover every matching run. The kind of work of a one-agent run is `single_agent/<agent>`. A refusal lists every reason, and the route answers 422.

`projection-analyst` argues from the research items and follows `service/agents/shared/lens.md`. `verdict-analyst` follows the same lenses and `service/agents/shared/verdict-questions.md`. The research agents are `business-analyst`, `competitor-analyst`, `management-analyst`, `call-analyst` and `call-trend-analyst`, which write sections, `judgment-analyst`, which writes judgments, and the reviewers `prose-reviewer` and `fact-checker`, which only report findings. A `Sections you write:` line names each writer's keys. A task input is lines: `Company:`, `Task:` (`write`, `pick_peers`, `judge`, `renew` or `review`), then `Sections:` or `Target:`, and `Panels:` when the page has panels; each definition says what it does with them. A definition lists service tools only, at most twelve except `company-assistant`, and every file under `service/agents/` is at most 600 words.

## Quarter updates

A quarter update renews what a new quarter made old in a researched company, without a second research run. `preview_quarter_update` answers with no agent: whether an update is offered and why not, the new quarter, the sections and judgments it can renew, the KPIs that wait, how many items wait for a research run because the annual report renews them, and the budget. It is offered when the company's depth is `researched` or `projected` and the new quarter's call section is missing or an item renewed by quarter needs renewal. The component `quarter_updates/` holds that rule, and the plan of the run checks its request against the same function.

`quarter_update` renews what a new quarter made old, with a default budget of 5 estimated dollars, and is refused with the reason of `preview_quarter_update` when that offers nothing. The request may hold `sections` (keys), `judgments` (targets) and `kpis` (`false` leaves out `kpi-reader`); a field left out takes what is selectable after the refresh. The step `refresh` refreshes the company, waits for it, and fixes the selection as lines of its text, `section <key>` or `judgment <target>`, because a saved item is no longer selectable; the plan reads the selection only from there. Then the waiting KPIs are read as in `read_kpis`, the new call section and `call_trends` go through the review rounds, and `judgment-analyst` confirms or replaces each selected judgment. `call_trends` waits for the call section, and `guidance_against_results` for the trends. The result names the sections that passed, those withheld and what was cut, counts the open prose points, counts the judgments renewed and names what still needs renewal.

## Questions

Each loaded company has one history of the owner's questions, with their follow-ups. It is apart from the research: a reply changes no section and no judgment. `send_message` stores a message and starts a `single_agent` run of `company-assistant` with a budget of 1 estimated dollar. The table `thread_message` holds the owner's messages only; a reply's state, text and usage are those of its run. A company has one reply at a time. `retry_message` gives a message whose reply failed, was cancelled or reached its budget a new run in the same place. Neither can be called from inside a run.

Every reply is a new conversation, so all it knows of earlier ones is the question's group, which `service/src/solidus/threads/usecases/reply_input.py` writes into its input. A text holds at most 4000 characters. `thread` groups, filters (`search`) and pages (`limit`, at most 50) in the use case, latest activity first.

The assistant's nine writing tools are `start_run`, used when the owner asks for work; `save_panel`, `replace_panel` and `remove_panel`, used when the owner asks for a panel to be made, changed or removed; `define_kpi` and `record_kpi_value`, used when such a panel needs a number the company reports and the service does not hold; and `set_projection_values`, `set_projection_reasoning` and `settle_projection`, used on the owner's word about the projection. `service/tests/unit/architecture/test_research_files.py` holds that set as `ASSISTANT_WRITING_TOOLS`; a stage that gives the assistant another writing tool adds it there.

The page is `/companies/<TICKER>/questions`, built from `web/src/features/thread/`, and is reached from the company's page: its Overview tab shows the latest questions and the box to ask one.
