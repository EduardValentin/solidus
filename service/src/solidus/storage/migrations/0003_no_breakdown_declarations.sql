CREATE TABLE no_breakdown_declaration (
    ticker TEXT COLLATE "C" NOT NULL,
    name TEXT COLLATE "C" NOT NULL CHECK (name IN ('segments', 'regions', 'products', 'channels')),
    declared_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (ticker, name)
);
