CREATE INDEX IF NOT EXISTS idx_transactions_tenant_compte_date
    ON core.transactions (tenant_id, compte_id, date_operation DESC, transaction_id DESC);