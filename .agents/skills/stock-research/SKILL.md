---
name: stock-research
description: Use when asked to research a US-listed company, update its research, or answer a question about a researched company.
---

# Stock research

The service does the work. Start it with its tools, relay what it answers, and write, check or fix nothing yourself. Ask the owner nothing while a run goes on. When the database is busy, call again.

A tool that is missing, or an answer that is a refusal other than `open_company` saying the company is not loaded: print one line with every reason and stop. There is no other way to do the work, so do not try one.

## Research or update

1. Take the ticker, and any peers the owner named.
2. When the owner explicitly asks for a full new research run, go to step 4. Otherwise call `open_company`. When the company is not loaded or its `depth` is neither `researched` nor `projected`, go to step 4.
3. When the owner named peers, print `A quarter update ignores the named peers; ask for a full new research run to use them.` Call `preview_quarter_update`. When `offered` is false, print its `reason` and start nothing. Otherwise print the `quarter`, the sections, judgments and waiting KPIs, the `annual_report_note` when there is one, and `budget_usd`. Call `start_run` with `kind` `quarter_update`, the ticker as `company` and `request` `{}`, and follow the run from step 5.
4. Call `start_run` with `kind` `research`, the ticker as `company`, and `request` `{"peers": ["LULU", "DECK"]}` when the owner named peers, `{}` otherwise. Keep the run's id.
5. Every 30 seconds call `run` with that id. Print each step whose status changed, with its label and new status.
6. The run has ended when its status is no longer `queued` or `running`. Print its `status_label`, its `result` or error, its usage for each model, its estimated dollars and its `estimate_note`.

## Question

1. Call `send_message` with the ticker as `company` and the owner's words as `text`. When the owner follows up on an earlier question, pass `follow_up_to`, the id of one of its messages, which `thread` gives.
2. Every 5 seconds call `thread` for the company until the reply to your message is no longer waiting or working.
3. Print the reply's text, or its error.

## Stop and continue

- To stop a run or a reply that is being written, call `cancel_run` with its run id.
- To go on with a failed or cancelled run, or one that ended at its budget, call `continue_run`. A run that ended at its budget needs a further budget: ask the owner for the amount. Then follow the run as above.

## Judging

This skill states no verdict. `/stock-verdict` does, when the owner asks for it.
