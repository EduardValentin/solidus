UPDATE panel
SET description = jsonb_set(description, '{series}', jsonb_build_array(
    description->'series'->0,
    '{"key":"net_income","axis":"bar","figure":{"name":"net_income","source":"line_item"}}'::jsonb,
    description->'series'->1,
    description->'series'->3
))
WHERE template_id = (SELECT id FROM layout_template WHERE name = 'Standard')
  AND key = 'revenue_and_margins' AND type = 'bar_line'
  AND description->'series' = '[
    {"key":"revenue","axis":"bar","figure":{"name":"revenue","source":"line_item"}},
    {"key":"gross_margin_pct","axis":"line","figure":{"name":"gross_margin_pct","source":"metric"}},
    {"key":"operating_margin_pct","axis":"line","figure":{"name":"operating_margin_pct","source":"metric"}},
    {"key":"net_margin_pct","axis":"line","figure":{"name":"net_margin_pct","source":"metric"}}
  ]'::jsonb;

UPDATE panel SET place = CASE WHEN place = 5 THEN 1 ELSE place + 1 END
WHERE template_id IN (
    SELECT template_id FROM panel JOIN layout_template ON template_id = layout_template.id
    WHERE layout_template.name = 'Standard' AND tab = 'overview' AND place BETWEEN 1 AND 5
    GROUP BY template_id
    HAVING array_agg(key ORDER BY place) = ARRAY[
        'tile_revenue', 'tile_operating_margin', 'tile_roic', 'tile_fcf', 'revenue_and_margins'
    ] AND array_agg(place ORDER BY place) = ARRAY[1,2,3,4,5]
) AND tab = 'overview' AND place BETWEEN 1 AND 5;
