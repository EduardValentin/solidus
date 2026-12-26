# Platform rules

Decisions that still bind the code. The pages under `docs/` describe how each feature behaves; these are the reasons a change must not break.

## Product

- A figure on a page traces to a stored row. No agent types one, and the browser computes none.
- The service does deterministic work. Agents judge, classify, read text and write prose.
- Agent work runs only when the owner starts it. A load or a refresh starts none.
- The UI, the tools and the agents call the same use cases. There is no second path around them.
- A panel is a stored description drawn by a fixed set of panel types, never code an agent wrote.
- Whether an assumption is on track is arithmetic, never an agent's choice.
- No judgment or assumption rests on the share price, its history or a short-term event.
- A cited figure is never guessed: a figure wrongly reported as supported is the worst outcome, and a false finding only costs a rewrite.
- A prose point never withholds a research section. A fact-check finding left after the second fix withholds it until what the finding names is cut.

## Interface

- Semantic HTML first; usable by keyboard and screen reader.
- Dark theme only, whatever the system prefers. Panels reflow to one column on a phone. Nothing needs hover.
- Every visual value comes from `designs/visual-spec.md`.

## Storage and runtime

- Postgres through psycopg 3, synchronous. Migrations are plain numbered SQL files recorded in `schema_migrations`.
- Columns are `TEXT`, `DATE`, `TIMESTAMPTZ`, `DOUBLE PRECISION`, `BOOLEAN` or `JSONB`.
- A component that reads figures while it holds a connection has its own connection pool, so that a shared pool cannot run dry.
- Each port has one contract module in `service/tests/port_contracts/`, run against its fake and against Postgres.
- Every container has a memory limit, so that the stack fits a small host it shares. Measure before raising one.

## Versions

- TypeScript stays on 5.x: `openapi-typescript` needs it.
- `eslint-plugin-jsx-a11y-x` stands in for `eslint-plugin-jsx-a11y`, which does not accept the ESLint used here.
