ALTER TABLE panel ADD COLUMN tab TEXT CHECK (tab IN ('overview', 'growth-returns', 'cash-debt', 'sales-mix', 'statements', 'peers', 'insiders'));

UPDATE panel
SET tab = standard.tab,
    place = CASE WHEN layout_template.name = 'Standard' THEN standard.place ELSE panel.place END
FROM layout_template, (VALUES
    ('tile_revenue', 1, 'overview'),
    ('tile_operating_margin', 2, 'overview'),
    ('tile_roic', 3, 'overview'),
    ('tile_fcf', 4, 'overview'),
    ('revenue_and_margins', 5, 'overview'),
    ('latest_quarter', 6, 'overview'),
    ('growth', 7, 'growth-returns'),
    ('returns', 8, 'growth-returns'),
    ('per_share', 9, 'growth-returns'),
    ('returns_table', 10, 'growth-returns'),
    ('compound_growth', 11, 'growth-returns'),
    ('debt', 12, 'cash-debt'),
    ('free_cash_flow', 13, 'cash-debt'),
    ('cash_spent', 14, 'cash-debt'),
    ('cash_spent_table', 15, 'cash-debt'),
    ('revenue_by_segment', 16, 'sales-mix'),
    ('revenue_by_product', 17, 'sales-mix'),
    ('revenue_by_channel', 18, 'sales-mix'),
    ('revenue_by_region', 19, 'sales-mix'),
    ('income_statement', 20, 'statements'),
    ('balance_sheet', 21, 'statements'),
    ('cash_flow', 22, 'statements'),
    ('quarterly_results', 23, 'statements'),
    ('income_statement_as_presented', 24, 'statements'),
    ('balance_sheet_as_presented', 25, 'statements'),
    ('cash_flow_as_presented', 26, 'statements'),
    ('peer_growth', 27, 'peers'),
    ('peer_margins', 28, 'peers'),
    ('peer_returns', 29, 'peers'),
    ('insider_transactions', 30, 'insiders')
) AS standard (key, place, tab)
WHERE layout_template.id = panel.template_id AND standard.key = panel.key;

UPDATE panel SET tab = 'overview' WHERE tab IS NULL;

ALTER TABLE panel ALTER COLUMN tab SET NOT NULL;

ALTER TABLE panel_override ADD COLUMN tab TEXT CHECK (tab IN ('overview', 'growth-returns', 'cash-debt', 'sales-mix', 'statements', 'peers', 'insiders'));
