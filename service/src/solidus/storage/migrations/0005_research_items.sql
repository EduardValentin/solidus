CREATE TABLE section (
    company TEXT COLLATE "C" NOT NULL REFERENCES company (ticker),
    key TEXT COLLATE "C" NOT NULL,
    title TEXT NOT NULL,
    body TEXT NOT NULL,
    fields JSONB NOT NULL DEFAULT '{}',
    status TEXT NOT NULL CHECK (status IN ('passed', 'has_findings')),
    findings JSONB NOT NULL DEFAULT '[]',
    period_end DATE NOT NULL,
    annual_fiscal_year INTEGER NOT NULL,
    run_id BIGINT,
    saved_at TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (company, key)
);

CREATE TABLE judgment (
    company TEXT COLLATE "C" NOT NULL REFERENCES company (ticker),
    target_kind TEXT NOT NULL CHECK (target_kind IN ('statement', 'line', 'panel', 'kpi')),
    target_name TEXT COLLATE "C" NOT NULL,
    level TEXT NOT NULL CHECK (level IN ('fine', 'watch', 'concern')),
    text TEXT NOT NULL,
    sources JSONB NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('passed', 'has_findings')),
    findings JSONB NOT NULL DEFAULT '[]',
    period_end DATE NOT NULL,
    annual_fiscal_year INTEGER NOT NULL,
    run_id BIGINT,
    saved_at TIMESTAMPTZ NOT NULL,
    confirmed_at TIMESTAMPTZ,
    PRIMARY KEY (company, target_kind, target_name)
);
