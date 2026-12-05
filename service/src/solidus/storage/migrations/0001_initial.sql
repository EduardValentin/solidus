CREATE TABLE company (
    ticker TEXT COLLATE "C" PRIMARY KEY,
    cik TEXT NOT NULL,
    name TEXT NOT NULL,
    fiscal_year_end TEXT NOT NULL,
    collected_at TIMESTAMPTZ NOT NULL,
    favourite BOOLEAN NOT NULL DEFAULT FALSE,
    loaded_at TIMESTAMPTZ,
    refreshed_at TIMESTAMPTZ
);

CREATE TABLE peer_link (
    ticker TEXT COLLATE "C" NOT NULL,
    peer TEXT COLLATE "C" NOT NULL,
    PRIMARY KEY (ticker, peer),
    CHECK (ticker <> peer)
);

CREATE TABLE filing (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    ticker TEXT COLLATE "C" NOT NULL,
    accession TEXT COLLATE "C" NOT NULL,
    form TEXT NOT NULL,
    filed DATE NOT NULL,
    period_end DATE,
    primary_document TEXT NOT NULL,
    items TEXT NOT NULL
);
CREATE INDEX filing_by_ticker ON filing (ticker, filed, accession);

CREATE TABLE fact (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    ticker TEXT COLLATE "C" NOT NULL,
    concept TEXT COLLATE "C" NOT NULL,
    unit TEXT COLLATE "C" NOT NULL,
    period_start DATE,
    period_end DATE NOT NULL,
    value DOUBLE PRECISION NOT NULL,
    accession TEXT COLLATE "C" NOT NULL,
    form TEXT NOT NULL,
    filed DATE NOT NULL
);
CREATE UNIQUE INDEX fact_key ON fact (ticker, concept, unit, period_start, period_end, accession) NULLS NOT DISTINCT;

CREATE TABLE filed_row (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    ticker TEXT COLLATE "C" NOT NULL,
    fiscal_year INTEGER NOT NULL,
    accession TEXT COLLATE "C" NOT NULL,
    statement TEXT COLLATE "C" NOT NULL,
    position INTEGER NOT NULL,
    depth INTEGER NOT NULL,
    concept TEXT COLLATE "C" NOT NULL,
    label TEXT NOT NULL,
    is_total BOOLEAN NOT NULL,
    period_start DATE,
    period_end DATE NOT NULL,
    value DOUBLE PRECISION NOT NULL,
    negated BOOLEAN NOT NULL,
    unit TEXT
);
CREATE INDEX filed_row_by_filing ON filed_row (ticker, accession, statement, position);

CREATE TABLE calculation_parent (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    ticker TEXT COLLATE "C" NOT NULL,
    accession TEXT COLLATE "C" NOT NULL,
    statement TEXT COLLATE "C" NOT NULL,
    concept TEXT NOT NULL,
    parent TEXT NOT NULL
);
CREATE INDEX calculation_parent_by_filing ON calculation_parent (ticker, accession, statement);

CREATE TABLE segment_figure (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    ticker TEXT COLLATE "C" NOT NULL,
    accession TEXT COLLATE "C" NOT NULL,
    concept TEXT COLLATE "C" NOT NULL,
    concept_label TEXT NOT NULL,
    dimensions JSONB NOT NULL,
    member_labels TEXT NOT NULL,
    period_start DATE,
    period_end DATE NOT NULL,
    value DOUBLE PRECISION NOT NULL
);
CREATE INDEX segment_figure_by_filing ON segment_figure (ticker, accession, concept);

CREATE TABLE mapping (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    ticker TEXT COLLATE "C" NOT NULL,
    line_item TEXT COLLATE "C" NOT NULL,
    expression TEXT NOT NULL,
    fiscal_year_from INTEGER,
    fiscal_year_to INTEGER,
    origin TEXT NOT NULL
);
CREATE INDEX mapping_by_line_item ON mapping (ticker, line_item);

CREATE TABLE not_reported_declaration (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    ticker TEXT COLLATE "C" NOT NULL,
    line_item TEXT COLLATE "C" NOT NULL,
    fiscal_year_from INTEGER,
    fiscal_year_to INTEGER
);
CREATE UNIQUE INDEX not_reported_declaration_key
    ON not_reported_declaration (ticker, line_item, fiscal_year_from, fiscal_year_to) NULLS NOT DISTINCT;

CREATE TABLE breakdown (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    ticker TEXT COLLATE "C" NOT NULL,
    name TEXT COLLATE "C" NOT NULL,
    line_item TEXT NOT NULL,
    members JSONB NOT NULL,
    fiscal_year_from INTEGER,
    fiscal_year_to INTEGER
);
CREATE INDEX breakdown_by_name ON breakdown (ticker, name);

CREATE TABLE breakdown_figure (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    ticker TEXT COLLATE "C" NOT NULL,
    breakdown TEXT COLLATE "C" NOT NULL,
    member TEXT NOT NULL,
    position INTEGER NOT NULL,
    fiscal_year INTEGER NOT NULL,
    period_end DATE NOT NULL,
    value DOUBLE PRECISION,
    share_pct DOUBLE PRECISION,
    growth_pct DOUBLE PRECISION
);
CREATE UNIQUE INDEX breakdown_figure_key ON breakdown_figure (ticker, breakdown, member, fiscal_year);

CREATE TABLE line_item_value (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    ticker TEXT COLLATE "C" NOT NULL,
    line_item TEXT COLLATE "C" NOT NULL,
    statement TEXT COLLATE "C" NOT NULL,
    period_type TEXT COLLATE "C" NOT NULL,
    fiscal_year INTEGER NOT NULL,
    fiscal_quarter INTEGER,
    period_end DATE NOT NULL,
    value DOUBLE PRECISION,
    status TEXT NOT NULL,
    expression TEXT,
    detail TEXT NOT NULL
);
CREATE UNIQUE INDEX line_item_value_key
    ON line_item_value (ticker, line_item, period_type, fiscal_year, fiscal_quarter) NULLS NOT DISTINCT;

CREATE TABLE metric_value (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    ticker TEXT COLLATE "C" NOT NULL,
    metric TEXT COLLATE "C" NOT NULL,
    period_type TEXT COLLATE "C" NOT NULL,
    fiscal_year INTEGER NOT NULL,
    fiscal_quarter INTEGER,
    value DOUBLE PRECISION,
    inputs TEXT NOT NULL,
    inputs_not_reported TEXT NOT NULL
);
CREATE UNIQUE INDEX metric_value_key
    ON metric_value (ticker, metric, period_type, fiscal_year, fiscal_quarter) NULLS NOT DISTINCT;

CREATE TABLE check_result (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    ticker TEXT COLLATE "C" NOT NULL,
    name TEXT COLLATE "C" NOT NULL,
    fiscal_year INTEGER,
    status TEXT NOT NULL,
    detail TEXT NOT NULL
);
CREATE UNIQUE INDEX check_result_key ON check_result (ticker, name, fiscal_year) NULLS NOT DISTINCT;

CREATE TABLE insider_transaction (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    ticker TEXT COLLATE "C" NOT NULL,
    accession TEXT COLLATE "C" NOT NULL,
    form TEXT NOT NULL,
    insider TEXT COLLATE "C" NOT NULL,
    role TEXT NOT NULL,
    date DATE NOT NULL,
    code TEXT COLLATE "C" NOT NULL,
    direction TEXT NOT NULL,
    shares DOUBLE PRECISION NOT NULL,
    price DOUBLE PRECISION,
    open_market BOOLEAN NOT NULL
);
CREATE INDEX insider_transaction_by_date ON insider_transaction (ticker, date);

CREATE TABLE document (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    ticker TEXT COLLATE "C" NOT NULL,
    kind TEXT NOT NULL,
    accession TEXT NOT NULL,
    period_end DATE,
    path TEXT COLLATE "C" NOT NULL,
    url TEXT,
    saved_at TIMESTAMPTZ
);
CREATE INDEX document_by_path ON document (path, ticker);

CREATE TABLE text_figure (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    ticker TEXT COLLATE "C" NOT NULL,
    name TEXT COLLATE "C" NOT NULL,
    period TEXT COLLATE "C" NOT NULL,
    value DOUBLE PRECISION NOT NULL,
    unit TEXT NOT NULL,
    document TEXT NOT NULL,
    passage TEXT,
    passage_sha256 TEXT NOT NULL,
    source_url TEXT,
    saved_at TIMESTAMPTZ
);
CREATE INDEX text_figure_by_name ON text_figure (ticker, name, period);

CREATE TABLE price (
    ticker TEXT COLLATE "C" PRIMARY KEY,
    as_of DATE NOT NULL,
    close DOUBLE PRECISION NOT NULL,
    source TEXT NOT NULL
);

CREATE TABLE split (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    ticker TEXT COLLATE "C" NOT NULL,
    date DATE NOT NULL,
    ratio DOUBLE PRECISION NOT NULL
);
CREATE INDEX split_by_date ON split (ticker, date);

CREATE TABLE projection_case (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    ticker TEXT COLLATE "C" NOT NULL,
    scenario TEXT COLLATE "C" NOT NULL,
    stage TEXT NOT NULL,
    revenue_growth_pct_year1 DOUBLE PRECISION NOT NULL,
    revenue_growth_pct_year5 DOUBLE PRECISION NOT NULL,
    net_margin_pct_year1 DOUBLE PRECISION NOT NULL,
    net_margin_pct_year5 DOUBLE PRECISION NOT NULL,
    fcf_margin_pct_year1 DOUBLE PRECISION NOT NULL,
    fcf_margin_pct_year5 DOUBLE PRECISION NOT NULL,
    share_count_change_pct DOUBLE PRECISION NOT NULL,
    dividend_per_share_year1 DOUBLE PRECISION NOT NULL,
    dividend_growth_pct DOUBLE PRECISION NOT NULL,
    pe_year5 DOUBLE PRECISION NOT NULL,
    base_fiscal_year INTEGER NOT NULL,
    price DOUBLE PRECISION NOT NULL,
    price_as_of DATE NOT NULL,
    dividends_per_share_total DOUBLE PRECISION NOT NULL,
    share_price_year5 DOUBLE PRECISION,
    yearly_return_pct DOUBLE PRECISION,
    computed_at TIMESTAMPTZ NOT NULL
);
CREATE UNIQUE INDEX projection_case_key ON projection_case (ticker, scenario);

CREATE TABLE projection_year (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    ticker TEXT COLLATE "C" NOT NULL,
    scenario TEXT COLLATE "C" NOT NULL,
    year_offset INTEGER NOT NULL,
    fiscal_year INTEGER NOT NULL,
    revenue DOUBLE PRECISION NOT NULL,
    diluted_shares DOUBLE PRECISION NOT NULL,
    revenue_growth_pct DOUBLE PRECISION,
    net_margin_pct DOUBLE PRECISION,
    net_income DOUBLE PRECISION,
    fcf_margin_pct DOUBLE PRECISION,
    fcf DOUBLE PRECISION,
    eps DOUBLE PRECISION,
    dividend_per_share DOUBLE PRECISION
);
CREATE UNIQUE INDEX projection_year_key ON projection_year (ticker, scenario, year_offset);

CREATE VIEW income_statement AS
    SELECT * FROM line_item_value WHERE period_type = 'FY' AND statement = 'income';
CREATE VIEW balance_sheet AS
    SELECT * FROM line_item_value WHERE period_type = 'FY' AND statement = 'balance';
CREATE VIEW cash_flow AS
    SELECT * FROM line_item_value WHERE period_type = 'FY' AND statement = 'cash_flow';
CREATE VIEW quarters AS
    SELECT * FROM line_item_value WHERE period_type IN ('Q', 'TTM');
