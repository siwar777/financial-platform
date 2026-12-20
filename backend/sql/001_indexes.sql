CREATE INDEX IF NOT EXISTS idx_transactions_tenant_date
    ON core.transactions (tenant_id, date_operation DESC, transaction_id DESC);

CREATE INDEX IF NOT EXISTS idx_transactions_tenant_compte
    ON core.transactions (tenant_id, compte_id);

CREATE INDEX IF NOT EXISTS idx_transactions_tenant_categorie
    ON core.transactions (tenant_id, categorie);