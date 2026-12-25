CREATE TABLE layout_template (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    name TEXT NOT NULL UNIQUE,
    is_default BOOLEAN NOT NULL DEFAULT false
);
CREATE UNIQUE INDEX layout_template_one_default ON layout_template (is_default) WHERE is_default;
INSERT INTO layout_template (name, is_default) VALUES ('Standard', true);

CREATE TABLE panel (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    template_id BIGINT REFERENCES layout_template ON DELETE CASCADE,
    company TEXT COLLATE "C" REFERENCES company (ticker),
    key TEXT NOT NULL,
    type TEXT NOT NULL,
    title TEXT NOT NULL,
    x INTEGER NOT NULL,
    y INTEGER NOT NULL,
    w INTEGER NOT NULL,
    h INTEGER NOT NULL,
    description JSONB NOT NULL,
    CONSTRAINT panel_has_one_owner CHECK ((template_id IS NULL) <> (company IS NULL)),
    UNIQUE (template_id, key),
    UNIQUE (company, key)
);

CREATE TABLE company_layout (
    company TEXT COLLATE "C" PRIMARY KEY REFERENCES company (ticker),
    template_id BIGINT NOT NULL REFERENCES layout_template
);

CREATE TABLE panel_override (
    company TEXT COLLATE "C" NOT NULL REFERENCES company (ticker),
    panel_id BIGINT NOT NULL REFERENCES panel ON DELETE CASCADE,
    x INTEGER,
    y INTEGER,
    w INTEGER,
    h INTEGER,
    title TEXT,
    hidden BOOLEAN NOT NULL DEFAULT false,
    PRIMARY KEY (company, panel_id)
);

CREATE TABLE seeded_panel (
    key TEXT PRIMARY KEY
);
