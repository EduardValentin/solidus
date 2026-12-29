CREATE TABLE gap_evidence (
    ticker TEXT NOT NULL,
    line_item TEXT NOT NULL,
    fiscal_year INTEGER NOT NULL,
    evidence JSONB NOT NULL,
    PRIMARY KEY (ticker, line_item, fiscal_year)
);
