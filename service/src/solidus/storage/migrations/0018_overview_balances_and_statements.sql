UPDATE panel SET place = place + 1
WHERE place >= 6 AND template_id IN (
    SELECT template_id FROM panel JOIN layout_template ON template_id = layout_template.id
    WHERE layout_template.name = 'Standard' AND key = 'latest_quarter' AND place = 6
);

UPDATE panel SET level = 'all_data'
WHERE template_id = (SELECT id FROM layout_template WHERE name = 'Standard')
  AND tab = 'statements' AND type = 'built_table' AND level = 'trend'
  AND key IN ('income_statement', 'balance_sheet', 'cash_flow', 'quarterly_results')
  AND description->>'table' = key;
