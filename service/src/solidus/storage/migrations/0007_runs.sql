CREATE TABLE run (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    kind TEXT NOT NULL,
    company TEXT COLLATE "C" NOT NULL REFERENCES company (ticker),
    request JSONB NOT NULL DEFAULT '{}',
    status TEXT NOT NULL DEFAULT 'queued'
        CHECK (status IN ('queued', 'running', 'completed', 'failed', 'cancelled', 'budget_reached')),
    error TEXT,
    result TEXT,
    conversation TEXT,
    budget_usd DOUBLE PRECISION NOT NULL,
    estimated_usd DOUBLE PRECISION NOT NULL DEFAULT 0,
    usage JSONB NOT NULL DEFAULT '[]',
    cancel_requested BOOLEAN NOT NULL DEFAULT false,
    job_id BIGINT REFERENCES job (id),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    started_at TIMESTAMPTZ,
    finished_at TIMESTAMPTZ
);
CREATE INDEX run_by_company ON run (company, id DESC);

CREATE TABLE run_event (
    run_id BIGINT NOT NULL REFERENCES run (id) ON DELETE CASCADE,
    seq INTEGER NOT NULL,
    at TIMESTAMPTZ NOT NULL DEFAULT now(),
    step TEXT,
    kind TEXT NOT NULL,
    payload JSONB NOT NULL DEFAULT '{}',
    PRIMARY KEY (run_id, seq)
);

ALTER TABLE section ADD CONSTRAINT section_run_id_is_a_run FOREIGN KEY (run_id) REFERENCES run (id);
ALTER TABLE judgment ADD CONSTRAINT judgment_run_id_is_a_run FOREIGN KEY (run_id) REFERENCES run (id);
