---
name: stock-verdict
description: Use when the owner asks for the verdict or the projections of a researched company.
---

# Stock verdict

## Principles

- We focus on fundamentals, not on short-term events.
- We do not gamble. We invest based on company fundamentals.
- Company fundamentals are the only thing that matters in the investing decision.
- The management team is as important as the fundamentals. A good company with a bad management team is uninvestable.
- We make no assumptions from technicals or price. Assumptions and judgments rest on long-term fundamentals, management competence and business facts.

The service does the work. Act only on its answers: start it with its tools, relay what it answers, and write, change or settle nothing yourself. Ask the owner nothing outside the conversation below. When the database is busy, call again.

A tool that is missing, or an answer that is a refusal: print one line with every reason and stop. There is no other way to do the work, so do not try one. The two refusals named below are the exceptions.

## Company

Call `open_company` with the ticker.

- Refused as not loaded, or no depth: print `<TICKER> is not loaded; load it in the app or with request_load` and stop.
- Depth `loaded`: print `<TICKER> is not researched; /stock-research <TICKER> does it` and stop.

## A run

1. Call `start_run` with the `kind` named, the ticker as `company` and `request` `{}`. Keep the run's id.
2. Every 30 seconds call `run` with that id. Print each step whose status changed, with its label and new status.
3. The run has ended when its status is no longer `queued` or `running`. Keep its usage for each model, its estimated dollars and its `estimate_note`. Unless it ended `completed`, print its `status_label` and error, and stop.

## Projection

1. Call `read_projection`. When it is refused because there is no projection, no case is valued, or the owner asked for a new proposal, do **A run** with kind `propose_projection`, then read it again.
2. Print the lens, the rationale, each case's `yearly_return_pct` and every warning.
3. When the owner gave a change with the request, send it first with `send_message`, as in **Conversation**, before looking for `settled`. Otherwise, when `state` is `settled`, go to **Verdict**; in any other state, `changed_since_settled` included, hold the conversation.

## Conversation

The owner talks in the projection history; the reply is what changes and settles the projection.

1. Send the owner's first message with `send_message`: the ticker as `company`, `projection` as `scope`, the owner's words unchanged as `text`. Keep the `question_id` it returns.
2. Send each later message the same way, with that `question_id` as `follow_up_to`.
3. Every 5 seconds call `thread` with `projection` as `scope` for the company until the reply is no longer waiting or working. Print the reply's text, or its error.
4. A reply that failed is sent again once: call `retry_message` with `company` and `message_id`, the message's `id`.
5. After each reply call `read_projection` again. Print the returns and warnings that changed. When `state` is `settled`, go to **Verdict**.

## Verdict

1. Do **A run** with kind `verdict`.
2. Call `read_verdict`. Print the conclusion, the judgment on business fundamentals, the judgment on management, the three returns with `returns_note`, and every finding left: those it returns and those the run's `result` names.
3. Print the usage of each run: tokens by model, estimated dollars and `estimate_note`.
