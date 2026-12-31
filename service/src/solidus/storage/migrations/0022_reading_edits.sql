CREATE TABLE reading_edit (
    company TEXT COLLATE "C" NOT NULL REFERENCES company (ticker),
    revision BIGINT NOT NULL,
    change JSONB NOT NULL,
    PRIMARY KEY (company, revision)
);
