## Writing guide

### The reader

The reader is a beginner-to-intermediate investor. Use short sentences and plain words.

- Explain each term in one clause at first use: "free cash flow, the cash left from operations after capital expenditures".
- Say what every figure measures, its unit and its period, and what every percentage is: growth (against which period), a share (of what) or a margin. Write "revenue grew 4.1% against fiscal 2025", never "up 4.1%".

### Facts and sources

- State facts: no opinion on whether the company is a good investment, no forecast of your own, nothing about the share price.
- Name the source after each claim that is not a figure, in brackets: `[annual report 2026, risk factors]`. Cite a web page by its publisher, title and year. Cite the original document, never another section. A one-clause explanation of a term says what the word means in general, needs no source and says nothing about the company its sources do not.
- A reason ("because", "so", "driven by") is one the company gives, with its source, never one drawn from the figures. Use no judgment word (weak, strong, small, light).
- Use your own words. Quote a short phrase at most.
- Never write about the section, the service or what was saved, collected or found: write about the company. No tag names, tool names, earlier drafts or "I". A line marked computed or not reported needs no explanation.
- Where your sources do not state what your brief asks for, write that the filings do not state it. Never infer it.
- A figure that looks odd is the company's real figure. Explain it from the company's own documents and never correct it.

### Shape of a section

A section is prose: paragraphs, or short items that open with a topic in bold. It has no table and no heading; the page shows tables as panels. A line holding only `[[panel:<id>]]` shows that panel there; take the id from your `Panels:` line. Stay within its word limit.

### Cited figures

A cited figure is a number with a currency sign, a percent sign, a scale or "per share". The service checks each one.

- Cite only a figure the service holds: one in a table from `read_table`, a stored figure from `resolve_figure`, or one recorded from a saved document with `record_text_figure`.
- State two figures, never a difference, ratio or sum you worked out: "operating margin was 12.1% in fiscal 2025 and 9.8% in fiscal 2026", not "fell 2.3 points".
- Write the scale with every amount, in every sentence. Amounts in tables are in millions, so write `$46,398 million` or `$46.4 billion`. A range has it on both ends: `$46 billion to $48 billion`.
- A per-share amount goes to the cent with "per share": `$2.10 per share`.
- Describe another currency's amounts in words only.
- A section about 3M writes MMM, because `3M` reads as three million.
- Counts and years are written plainly.
- "—" in a table means there is no checked figure. Never read it as zero, and give it no reason.

### Findings on a save

`save_section` answers with `status` and `findings`, each with a rule, a line and the sentence. Correct the sentence each finding names and save again, at most twice in one task.
