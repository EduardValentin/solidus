CREATE TABLE thread_message (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    company TEXT COLLATE "C" NOT NULL REFERENCES company (ticker),
    text TEXT NOT NULL,
    question_id BIGINT REFERENCES thread_message (id),
    run_id BIGINT NOT NULL REFERENCES run (id),
    sent_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX thread_message_by_company ON thread_message (company, id);

ALTER TABLE run ADD COLUMN started_by BIGINT REFERENCES run (id);
CREATE INDEX run_by_starter ON run (started_by);
