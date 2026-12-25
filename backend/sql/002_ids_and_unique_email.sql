-- Auto-increment ids for new users and companies
CREATE SEQUENCE IF NOT EXISTS core.utilisateurs_user_id_seq;
SELECT setval('core.utilisateurs_user_id_seq',
              (SELECT COALESCE(MAX(user_id), 0) FROM core.utilisateurs) + 1, false);
ALTER TABLE core.utilisateurs
    ALTER COLUMN user_id SET DEFAULT nextval('core.utilisateurs_user_id_seq');

CREATE SEQUENCE IF NOT EXISTS core.entreprises_tenant_id_seq;
SELECT setval('core.entreprises_tenant_id_seq',
              (SELECT COALESCE(MAX(tenant_id), 0) FROM core.entreprises) + 1, false);
ALTER TABLE core.entreprises
    ALTER COLUMN tenant_id SET DEFAULT nextval('core.entreprises_tenant_id_seq');

-- One account per email address (case-insensitive)
CREATE UNIQUE INDEX IF NOT EXISTS uq_utilisateurs_email
    ON core.utilisateurs (lower(email));