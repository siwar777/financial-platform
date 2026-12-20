CREATE SEQUENCE IF NOT EXISTS core.transactions_transaction_id_seq;
SELECT setval('core.transactions_transaction_id_seq',
              (SELECT COALESCE(MAX(transaction_id), 0) FROM core.transactions) + 1, false);
ALTER TABLE core.transactions
    ALTER COLUMN transaction_id SET DEFAULT nextval('core.transactions_transaction_id_seq');

CREATE SEQUENCE IF NOT EXISTS core.comptes_bancaires_compte_id_seq;
SELECT setval('core.comptes_bancaires_compte_id_seq',
              (SELECT COALESCE(MAX(compte_id), 0) FROM core.comptes_bancaires) + 1, false);
ALTER TABLE core.comptes_bancaires
    ALTER COLUMN compte_id SET DEFAULT nextval('core.comptes_bancaires_compte_id_seq');

-- Faster duplicate detection by bank reference
CREATE INDEX IF NOT EXISTS idx_transactions_tenant_reference
    ON core.transactions (tenant_id, reference_bancaire);