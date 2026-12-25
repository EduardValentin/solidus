ALTER TABLE panel
    ADD COLUMN place INTEGER,
    ADD COLUMN level TEXT CHECK (level IN ('glance', 'trend', 'all_data'));

UPDATE panel
SET place = ordered.place, level = CASE panel.type WHEN 'figure' THEN 'glance' ELSE 'trend' END
FROM (SELECT id, row_number() OVER (PARTITION BY template_id, company ORDER BY y, x, id) AS place FROM panel) AS ordered
WHERE ordered.id = panel.id;

UPDATE panel
SET place = standard.place
FROM layout_template, (VALUES
    ('tile_revenue', 1),
    ('revenue_and_margins', 5),
    ('returns', 6),
    ('cash_spent', 9),
    ('per_share', 15),
    ('income_statement', 16)
) AS standard (key, place)
WHERE layout_template.id = panel.template_id AND layout_template.name = 'Standard' AND standard.key = panel.key;

ALTER TABLE panel
    ALTER COLUMN place SET NOT NULL,
    ALTER COLUMN level SET NOT NULL,
    DROP COLUMN x,
    DROP COLUMN y,
    DROP COLUMN w,
    DROP COLUMN h;

ALTER TABLE panel_override
    ADD COLUMN place INTEGER,
    ADD COLUMN level TEXT CHECK (level IN ('glance', 'trend', 'all_data')),
    DROP COLUMN x,
    DROP COLUMN y,
    DROP COLUMN w,
    DROP COLUMN h;
