CREATE TABLE kpi (
    company TEXT COLLATE "C" NOT NULL REFERENCES company (ticker),
    name TEXT COLLATE "C" NOT NULL,
    label TEXT NOT NULL,
    meaning TEXT NOT NULL,
    unit TEXT NOT NULL CHECK (unit IN ('USD', 'USD per share', 'percent', 'count')),
    period_type TEXT NOT NULL CHECK (period_type IN ('FY', 'Q')),
    where_reported TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (company, name)
);

CREATE TABLE kpi_value (
    company TEXT COLLATE "C" NOT NULL,
    name TEXT COLLATE "C" NOT NULL,
    fiscal_year INTEGER NOT NULL,
    fiscal_quarter INTEGER CHECK (fiscal_quarter BETWEEN 1 AND 4),
    value DOUBLE PRECISION NOT NULL,
    number_as_written TEXT NOT NULL,
    scale TEXT NOT NULL,
    document TEXT NOT NULL,
    passage TEXT,
    passage_sha256 TEXT NOT NULL,
    scale_passage TEXT,
    row_label TEXT,
    cell_position INTEGER,
    origin TEXT NOT NULL CHECK (origin IN ('rule', 'agent')),
    recorded_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    FOREIGN KEY (company, name) REFERENCES kpi (company, name) ON DELETE CASCADE
);

CREATE UNIQUE INDEX kpi_value_key ON kpi_value (company, name, fiscal_year, fiscal_quarter) NULLS NOT DISTINCT;
