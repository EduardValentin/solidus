ALTER TABLE projection_tree
    ADD COLUMN lens TEXT CHECK (lens IN ('growth', 'quality-growth', 'value', 'dividend', 'speculative')),
    ADD COLUMN rationale TEXT;

ALTER TABLE projection_node ADD COLUMN basis TEXT;
