# Stored research and what is computed from it

Read it before changing research items, the verdict, projections, KPIs, figure addresses or explanations.

## Research items

Research is stored as items in the database. A **section** is prose under a key of the catalogue (`service/src/solidus/research_items/usecases/catalogue.py`): the eleven fixed keys and `calls/<quarter>`, such as `calls/FY2026Q1`; `verdict` is saved with `save_verdict` only. A **judgment** is a level (`fine`, `watch`, `concern`), at most 80 words and at least one source (a figure, a saved document or a table) on a target: `statement:<key>`, `line:<source>:<name>`, `panel:<id>` or `kpi:<name>`. Saving a key or a target again replaces it.

A section shows a panel of the company's page with a line that holds only `[[panel:<id>]]`; the line counts as no word and holds no figure. A reference to a panel that is not on the page, hidden ones included, or one that shares its line with other text, is refused, and so is a judgment on such a panel.

Every save is checked with no agent and answers `passed` or `has_findings` with each finding's rule, line and sentence: an unstored figure, an unreadable or ambiguous scale, a table, a heading, too many words or an excluded phrase. A wrong input is refused with every reason at once. Each item records the company's latest period; `read_research` shows which need renewal, and `confirm_judgment` restamps a judgment that still holds. A company with a passed section other than the verdict has the depth `researched`, which a judgment alone does not give, and `open_company` lists the items that need renewal under `waiting`.

## The stored verdict

A company has at most one verdict: the section `verdict`, at most 900 words, with two judgments, `business_fundamentals` and `management`, each `passes` or `fails`. The service computes the conclusion (`conclusion` in `service/src/solidus/figures/verdict.py`): `investable` when both pass, else `uninvestable`. No operation takes a conclusion.

- `save_verdict` needs a settled projection and a body in which each of the ten questions (`service/src/solidus/research_items/usecases/verdict_questions.py`) opens a paragraph in bold, in order, with a paragraph opening `**Judgment:**` after the fifth and the tenth. A refusal lists every reason. The text is checked like any section's.
- `read_verdict` answers `missing`, `passed` or `has_findings`, and gives the bull, base and bear returns of the stored projection at that moment. They are never stored with the verdict and never change the conclusion. `projection_changed_since` is true when the projection was changed after the settling the verdict rests on.
- A later annual report makes it need renewal.

## Stored projections

A company has at most one stored projection: a tree of figures (at most 60 nodes), the values of its bull, base and bear cases, and the years calculated from them. It needs a loaded company with a closing price; unfinished research does not stop it.

- `save_projection_tree` replaces the tree. A node with a `formula` is computed; one without is an assumption whose values each case gives. A node's `reported` address gives its base-year value, else its `base_value`; it may not be a projection figure.
- The first values of a case carry every assumption for five years; later calls may carry one entry. A save that changes the base year or the set of assumptions is refused unless `values` carries every assumption of every case that had values.
- Every write recalculates all valued cases on the stored price of that day, in one transaction under the company lock. A refresh changes nothing in a stored projection.
- A projection has a lens (`growth`, `quality-growth`, `value`, `dividend` or `speculative`), a rationale of at most 300 words and, for each assumption, a basis of at most 60 words. `set_projection_reasoning` replaces the parts it is given and keeps the others; it recalculates nothing and counts as a change. A rationale or basis with a table, a heading, an excluded phrase or a figure that is not stored is refused. A saved tree keeps them; a node that is removed or gets a formula loses its basis.
- `settle_projection` needs all three cases valued, a lens and a basis for every assumption. The `state` is `proposed`, `settled` or `changed_since_settled`, and a settled company has the depth `projected`.
- A run of kind `propose_projection` proposes one (see [agent runs](runs.md#agent-runs)), and it is settled in a question and its follow-ups: `projection-assistant` reads the stored projection before every answer about it, stores a change on the owner's word, takes no reason from the share price, a chart or a short-term event, opens the changed basis with "The owner settled" and settles when the owner says so. The rules are `service/agents/shared/settling.md`, and the lenses `service/agents/shared/lens.md`.
- A refusal stores nothing and lists every reason in `reasons`; the route answers status 422.

Tracking says whether each assumption (a node with no formula) that names a reported figure holds. The rule is `tracking_status` in `service/src/solidus/figures/tracking.py`; no operation takes a status, and none is stored.

- The assumed value is compared with the figure's `FY` value for the latest fiscal year after the base year, within the five projected years, that has one and ended whole years after it.
- It is `on_track` within 5% of the absolute assumed value, or within 1.0 point for a `percent` node; `ahead` when better by more, `behind` when worse by more. Higher is better unless the node says `lower`.
- A year in progress is judged on the `TTM` value of quarter 1 to 3 and returned apart. The counted status is the completed year's, else the year in progress's, else `no_data`.
- `list_projections` filters by company (`query`), `status` and `min_return_pct`, the last two read in `case` (`base` when empty), and pages with `limit` (50, at most 200) and `offset`.

## Figure addresses

Every stored figure of a loaded company has one address: the company, the source (`line_item`, `metric`, `breakdown`, `text_figure`, `kpi` or `projection`), the name and the period type (`FY`, `Q` or `TTM`). `list_figures` shows every address a company has, with its label and unit and no values. `resolve_figure` returns one figure: a point per period with the fiscal year, the quarter, the period end, the value and a status. Values are the stored numbers, not scaled to millions.

A breakdown member is named `<breakdown>/<member>`, such as `segments/North America`, and has annual values only. A text figure has an address when its period is written `FY2026` or `FY2026 Q4`. A KPI has an address for its own period type, `FY` or `Q`, also while it has no value. A projection figure is named `<case>/<figure>`, such as `base/revenue`, has annual values only, over the five projected years, each with the status `projected`, and exists for every node and derived figure of a case that has values. The share price and the yearly return of a case have one year only and no address; `read_projection` returns them. A line the company does not report keeps the status `not_reported` and an empty value. A metric or a breakdown member with no value has the status `unmapped`.

A resolve is refused with a sentence that says what is missing: the company, the source, or the name with that period type.

## KPIs

A KPI is a number that only one company reports, such as stores opened. `define_kpi` stores its name (`stores_opened`), label, meaning (at most 40 words), unit (`USD`, `USD per share`, `percent` or `count`), period type (`FY` or `Q`) and the kind of document that reports it. Defining a name again replaces it; the unit and period type cannot change once it has values.

`record_kpi_value` stores a value for a period written `FY2026` or `FY2026 Q4` only after checking that the quoted passage of that saved document of the company holds the number with its scale. Recording a period again replaces its value. A value from a table row keeps the row's label and cell. For a web page only a fingerprint of the passage is kept. A refusal lists its reasons: the route answers 422 and both the route and the tool return `error` and `reasons`.

`list_kpis` returns at most 200 KPIs, each with its latest value and the period waiting to be read, and how many more follow. When the company's latest period of a KPI's type has no value, `open_company` says so under `waiting`, such as `FY2026 Q2 filed, 3 KPIs not yet read`. Nothing is read automatically.

`read_kpis_by_rule` reads each waiting KPI, with no agent, from the document of its kind for the new period: the annual report section that ends with the period, or the first press release at most 100 days after it. It takes the number in the same cell of the row that carries the label of the last value, stores it with origin `rule` only when exactly one such row passes the quoted-figure check, and otherwise says why. A `web` KPI, and one whose last value was not read from a table row, is left to the `read_kpis` run, whose values have origin `agent`.

The tables are `kpi` and `kpi_value`.

## Explanations

`explain_figure` returns a figure's label, unit and stored entry, and three things computed when it is read: a metric's formula worked with the company's own figures, where the latest value sits among the latest ten annual values, and the latest annual value of each linked peer. Beside every value stands its `text`, written as the tables write it. A KPI is explained by its own label and meaning. `period_type` is `FY` unless given. `list_explanations` lists the entries of one kind: `line_item`, `metric`, `breakdown`, `source`, `panel_type`, `judgment_level` or `status`.

The entries are Python data in `service/src/solidus/explanations/usecases/*_entries.py`. A new line item, metric, breakdown kind, figure source, panel type, judgment level or status needs an entry, and a new metric route needs its formula text; the unit tests under `service/tests/unit/explanations/` fail without them.
