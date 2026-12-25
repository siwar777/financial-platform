CREATE TABLE IF NOT EXISTS core.audit_log (
    audit_id   BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    tenant_id  BIGINT,
    user_id    BIGINT,
    action     TEXT NOT NULL,
    details    JSONB NOT NULL DEFAULT '{}'::jsonb,
    ip_address TEXT
);

CREATE INDEX IF NOT EXISTS idx_audit_tenant_date ON core.audit_log (tenant_id, created_at DESC);
CREATE INDEX IF NOT EXISTS idx_audit_action ON core.audit_log (action, created_at DESC);