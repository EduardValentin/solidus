CREATE TABLE projection_tree (
    company TEXT COLLATE "C" PRIMARY KEY REFERENCES company (ticker),
    base_fiscal_year INTEGER NOT NULL,
    price DOUBLE PRECISION,
    price_as_of DATE,
    changed_at TIMESTAMPTZ NOT NULL,
    settled_at TIMESTAMPTZ
);

CREATE TABLE projection_node (
    company TEXT COLLATE "C" NOT NULL REFERENCES projection_tree (company) ON DELETE CASCADE,
    position INTEGER NOT NULL,
    name TEXT NOT NULL,
    label TEXT NOT NULL,
    unit TEXT NOT NULL,
    formula TEXT,
    better TEXT NOT NULL CHECK (better IN ('higher', 'lower')),
    base_value DOUBLE PRECISION,
    reported_source TEXT,
    reported_name TEXT,
    reported_period_type TEXT,
    PRIMARY KEY (company, name)
);

CREATE TABLE projection_value (
    company TEXT COLLATE "C" NOT NULL,
    scenario TEXT NOT NULL CHECK (scenario IN ('bull', 'base', 'bear')),
    node TEXT NOT NULL,
    year_offset INTEGER NOT NULL CHECK (year_offset BETWEEN 1 AND 5),
    value DOUBLE PRECISION NOT NULL,
    PRIMARY KEY (company, scenario, node, year_offset),
    FOREIGN KEY (company, node) REFERENCES projection_node (company, name) ON DELETE CASCADE
);

CREATE TABLE projected_year (
    company TEXT COLLATE "C" NOT NULL REFERENCES projection_tree (company) ON DELETE CASCADE,
    scenario TEXT NOT NULL CHECK (scenario IN ('bull', 'base', 'bear')),
    year_offset INTEGER NOT NULL CHECK (year_offset BETWEEN 0 AND 5),
    fiscal_year INTEGER NOT NULL,
    figure TEXT NOT NULL,
    value DOUBLE PRECISION,
    PRIMARY KEY (company, scenario, year_offset, figure)
);
