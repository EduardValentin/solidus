ALTER TABLE thread_message ADD COLUMN scope TEXT NOT NULL DEFAULT 'company'
    CHECK (scope IN ('company', 'projection'));
