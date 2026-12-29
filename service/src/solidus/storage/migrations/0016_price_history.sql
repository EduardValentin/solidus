CREATE TABLE price_history (
    ticker TEXT COLLATE "C" PRIMARY KEY REFERENCES price(ticker) ON DELETE CASCADE,
    source TEXT NOT NULL,
    history JSONB NOT NULL
);

DELETE FROM panel
WHERE template_id = (SELECT id FROM layout_template WHERE name = 'Standard')
  AND type = 'built_table'
  AND key IN ('income_statement_as_presented', 'balance_sheet_as_presented', 'cash_flow_as_presented')
  AND description->>'table' = key;
