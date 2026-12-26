---
name: explaining-financial-concepts
description: Use when asked to explain any financial, accounting, or economic term or concept — amortization, ROIC, constant currency, FCF, NOPAT, margins, multiples, and the like — whether asked standalone or mid-analysis.
compatibility: >-
  Prose only. Needs a filing or the repository's artifacts on hand when the
  explanation is anchored to a real company.
metadata:
  status: experimental
---

# Explaining Financial Concepts

Assume the reader is smart and not a finance professional. They want the
machinery, not a definition to memorize.

## Answer first

- Define the term in plain words in the first two sentences. No preamble.
- Define every piece of jargon inline the first time it appears, including
  inside the explanation of another term.
- Match the register asked for. "Very shortly" means a few lines.

## Then one worked example

- Small round numbers the reader can check while reading. Never teach the
  mechanism with the company's real figures — too big, too noisy.
- Hold everything constant except the thing being explained, so the reader can
  see what caused what.
- Run it over enough periods to reach the punchline; most accounting mechanisms
  show nothing in a single period.

## Lay it out so it can be read

The layout is the explanation.

- One statement at a time, vertically, the way a real statement reads. Never two
  side by side, and never repeat a column name across two of them.
- Label every column for what it actually is — never `Other`. Name the property
  doing the work in the example.
- Never write a percentage change bare. Give the period and both endpoints, with
  the percentage last: "NOPAT went from $6.1B to $11.5B between FY2023 and
  FY2025, up 90%" — not "NOPAT +90%". A lone percentage makes the reader guess
  the window and the base, and they will guess wrong.
- Don't borrow a real accounting caption unless the column matches it exactly. A
  familiar-but-wrong label misleads worse than a vague one.

## Close on the real company

- Quote the primary source for how this company does it; policy is a choice, and
  the choice is the interesting part.
- Verify every real figure against the filing or the repository's artifacts,
  never from memory.
- Say what it changes: which decision moves, which number not to trust at face
  value.
- Flag non-GAAP and management-chosen measures, and say plainly which numbers
  rest on judgment rather than fact.

## If the reader says they didn't get it

Rebuild, don't restate. Change the form — a table becomes vertical statements, a
formula becomes arithmetic with real digits — and start from the part they said
broke.
