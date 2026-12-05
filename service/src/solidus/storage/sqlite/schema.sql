CREATE TABLE IF NOT EXISTS schema_version (version INTEGER NOT NULL);

CREATE TABLE IF NOT EXISTS company (
    ticker TEXT PRIMARY KEY,
    role TEXT NOT NULL,
    cik TEXT NOT NULL,
    name TEXT NOT NULL,
    fiscal_year_end TEXT NOT NULL,
    collected_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS filing (
    ticker TEXT NOT NULL,
    accession TEXT NOT NULL,
    form TEXT NOT NULL,
    filed TEXT NOT NULL,
    period_end TEXT,
    primary_document TEXT NOT NULL,
    items TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS fact (
    ticker TEXT NOT NULL,
    concept TEXT NOT NULL,
    unit TEXT NOT NULL,
    period_start TEXT,
    period_end TEXT NOT NULL,
    value REAL NOT NULL,
    accession TEXT NOT NULL,
    form TEXT NOT NULL,
    filed TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS filed_row (
    ticker TEXT NOT NULL,
    fiscal_year INTEGER NOT NULL,
    accession TEXT NOT NULL,
    statement TEXT NOT NULL,
    position INTEGER NOT NULL,
    depth INTEGER NOT NULL,
    concept TEXT NOT NULL,
    label TEXT NOT NULL,
    is_total INTEGER NOT NULL,
    period_start TEXT,
    period_end TEXT NOT NULL,
    value REAL NOT NULL,
    negated INTEGER NOT NULL,
    unit TEXT
);

CREATE TABLE IF NOT EXISTS calculation_parent (
    ticker TEXT NOT NULL,
    accession TEXT NOT NULL,
    statement TEXT NOT NULL,
    concept TEXT NOT NULL,
    parent TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS segment_figure (
    ticker TEXT NOT NULL,
    accession TEXT NOT NULL,
    concept TEXT NOT NULL,
    concept_label TEXT NOT NULL,
    dimensions TEXT NOT NULL,
    member_labels TEXT NOT NULL,
    period_start TEXT,
    period_end TEXT NOT NULL,
    value REAL NOT NULL
);

CREATE TABLE IF NOT EXISTS mapping (
    id INTEGER PRIMARY KEY,
    ticker TEXT NOT NULL,
    line_item TEXT NOT NULL,
    expression TEXT NOT NULL,
    fiscal_year_from INTEGER,
    fiscal_year_to INTEGER,
    origin TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS not_reported_declaration (
    ticker TEXT NOT NULL,
    line_item TEXT NOT NULL,
    fiscal_year_from INTEGER,
    fiscal_year_to INTEGER
);

CREATE TABLE IF NOT EXISTS breakdown (
    id INTEGER PRIMARY KEY,
    ticker TEXT NOT NULL,
    name TEXT NOT NULL,
    line_item TEXT NOT NULL,
    members TEXT NOT NULL,
    fiscal_year_from INTEGER,
    fiscal_year_to INTEGER
);

CREATE TABLE IF NOT EXISTS breakdown_figure (
    ticker TEXT NOT NULL,
    breakdown TEXT NOT NULL,
    member TEXT NOT NULL,
    position INTEGER NOT NULL,
    fiscal_year INTEGER NOT NULL,
    period_end TEXT NOT NULL,
    value REAL,
    share_pct REAL,
    growth_pct REAL
);

CREATE TABLE IF NOT EXISTS line_item_value (
    ticker TEXT NOT NULL,
    line_item TEXT NOT NULL,
    statement TEXT NOT NULL,
    period_type TEXT NOT NULL,
    fiscal_year INTEGER NOT NULL,
    fiscal_quarter INTEGER,
    period_end TEXT NOT NULL,
    value REAL,
    status TEXT NOT NULL,
    expression TEXT,
    detail TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS metric_value (
    ticker TEXT NOT NULL,
    metric TEXT NOT NULL,
    period_type TEXT NOT NULL,
    fiscal_year INTEGER NOT NULL,
    fiscal_quarter INTEGER,
    value REAL,
    inputs TEXT NOT NULL,
    inputs_not_reported TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS check_result (
    ticker TEXT NOT NULL,
    name TEXT NOT NULL,
    fiscal_year INTEGER,
    status TEXT NOT NULL,
    detail TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS insider_transaction (
    ticker TEXT NOT NULL,
    accession TEXT NOT NULL,
    form TEXT NOT NULL,
    insider TEXT NOT NULL,
    role TEXT NOT NULL,
    date TEXT NOT NULL,
    code TEXT NOT NULL,
    direction TEXT NOT NULL,
    shares REAL NOT NULL,
    price REAL,
    open_market INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS document (
    ticker TEXT NOT NULL,
    kind TEXT NOT NULL,
    accession TEXT NOT NULL,
    period_end TEXT,
    path TEXT NOT NULL,
    url TEXT,
    saved_at TEXT
);

CREATE TABLE IF NOT EXISTS text_figure (
    ticker TEXT NOT NULL,
    name TEXT NOT NULL,
    period TEXT NOT NULL,
    value REAL NOT NULL,
    unit TEXT NOT NULL,
    document TEXT NOT NULL,
    passage TEXT,
    passage_sha256 TEXT NOT NULL,
    source_url TEXT,
    saved_at TEXT
);

CREATE TABLE IF NOT EXISTS price (
    ticker TEXT PRIMARY KEY,
    as_of TEXT NOT NULL,
    close REAL NOT NULL,
    source TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS split (
    ticker TEXT NOT NULL,
    date TEXT NOT NULL,
    ratio REAL NOT NULL
);

CREATE TABLE IF NOT EXISTS projection_case (
    ticker TEXT NOT NULL,
    scenario TEXT NOT NULL,
    stage TEXT NOT NULL,
    revenue_growth_pct_year1 REAL NOT NULL,
    revenue_growth_pct_year5 REAL NOT NULL,
    net_margin_pct_year1 REAL NOT NULL,
    net_margin_pct_year5 REAL NOT NULL,
    fcf_margin_pct_year1 REAL NOT NULL,
    fcf_margin_pct_year5 REAL NOT NULL,
    share_count_change_pct REAL NOT NULL,
    dividend_per_share_year1 REAL NOT NULL,
    dividend_growth_pct REAL NOT NULL,
    pe_year5 REAL NOT NULL,
    base_fiscal_year INTEGER NOT NULL,
    price REAL NOT NULL,
    price_as_of TEXT NOT NULL,
    dividends_per_share_total REAL NOT NULL,
    share_price_year5 REAL,
    yearly_return_pct REAL,
    computed_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS projection_year (
    ticker TEXT NOT NULL,
    scenario TEXT NOT NULL,
    year_offset INTEGER NOT NULL,
    fiscal_year INTEGER NOT NULL,
    revenue REAL NOT NULL,
    diluted_shares REAL NOT NULL,
    revenue_growth_pct REAL,
    net_margin_pct REAL,
    net_income REAL,
    fcf_margin_pct REAL,
    fcf REAL,
    eps REAL,
    dividend_per_share REAL
);

CREATE UNIQUE INDEX IF NOT EXISTS fact_key
    ON fact (ticker, concept, unit, COALESCE(period_start, ''), period_end, accession);

CREATE UNIQUE INDEX IF NOT EXISTS not_reported_declaration_key
    ON not_reported_declaration (ticker, line_item, COALESCE(fiscal_year_from, 0), COALESCE(fiscal_year_to, 0));

CREATE UNIQUE INDEX IF NOT EXISTS line_item_value_key
    ON line_item_value (ticker, line_item, period_type, fiscal_year, COALESCE(fiscal_quarter, 0));

CREATE UNIQUE INDEX IF NOT EXISTS metric_value_key
    ON metric_value (ticker, metric, period_type, fiscal_year, COALESCE(fiscal_quarter, 0));

CREATE UNIQUE INDEX IF NOT EXISTS breakdown_figure_key
    ON breakdown_figure (ticker, breakdown, member, fiscal_year);

CREATE UNIQUE INDEX IF NOT EXISTS check_result_key
    ON check_result (ticker, name, COALESCE(fiscal_year, 0));

CREATE UNIQUE INDEX IF NOT EXISTS projection_case_key
    ON projection_case (ticker, scenario);

CREATE UNIQUE INDEX IF NOT EXISTS projection_year_key
    ON projection_year (ticker, scenario, year_offset);

CREATE VIEW IF NOT EXISTS income_statement AS
    SELECT * FROM line_item_value WHERE period_type = 'FY' AND statement = 'income';

CREATE VIEW IF NOT EXISTS balance_sheet AS
    SELECT * FROM line_item_value WHERE period_type = 'FY' AND statement = 'balance';

CREATE VIEW IF NOT EXISTS cash_flow AS
    SELECT * FROM line_item_value WHERE period_type = 'FY' AND statement = 'cash_flow';

CREATE VIEW IF NOT EXISTS quarters AS
    SELECT * FROM line_item_value WHERE period_type IN ('Q', 'TTM');
