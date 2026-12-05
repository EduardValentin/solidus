ALTER TABLE company ALTER COLUMN collected_at DROP NOT NULL;
ALTER TABLE company ADD COLUMN sic TEXT;

ALTER TABLE peer_link ADD CONSTRAINT peer_link_ticker_is_a_company FOREIGN KEY (ticker) REFERENCES company (ticker);
ALTER TABLE peer_link ADD CONSTRAINT peer_link_peer_is_a_company FOREIGN KEY (peer) REFERENCES company (ticker);

CREATE TABLE job (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    kind TEXT NOT NULL CHECK (kind IN ('load_company', 'refresh_company', 'agent_run')),
    company TEXT COLLATE "C" NOT NULL,
    payload JSONB NOT NULL DEFAULT '{}',
    status TEXT NOT NULL DEFAULT 'queued' CHECK (status IN ('queued', 'running', 'done', 'failed', 'cancelled')),
    progress TEXT,
    error TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    started_at TIMESTAMPTZ,
    finished_at TIMESTAMPTZ
);
CREATE INDEX job_waiting_by_company ON job (company, id) WHERE status IN ('queued', 'running');
CREATE INDEX job_queued_oldest_first ON job (id) WHERE status = 'queued';
