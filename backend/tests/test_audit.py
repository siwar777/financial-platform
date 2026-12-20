import uuid

from sqlalchemy import text

from app.core import roles
from app.core.database import SessionLocal
from tests.conftest import PASSWORD, find_user


def db_scalar(query, **params):
    db = SessionLocal()
    try:
        return db.execute(text(query), params).scalar()
    finally:
        db.close()


def db_exec(query, **params):
    db = SessionLocal()
    try:
        db.execute(text(query), params)
        db.commit()
    finally:
        db.close()


def test_login_success_is_logged(client):
    email = find_user(tenant_id=1)
    q = "SELECT COUNT(*) FROM core.audit_log WHERE action = 'login_success' AND tenant_id = 1"
    before = db_scalar(q)
    assert client.post("/auth/login", data={"username": email, "password": PASSWORD}).status_code == 200
    assert db_scalar(q) == before + 1


def test_failed_logins_are_logged(client):
    email = find_user(tenant_id=1)
    q = ("SELECT COUNT(*) FROM core.audit_log "
         "WHERE action = 'login_failed' AND details->>'email' = :e AND tenant_id = 1")
    before = db_scalar(q, e=email)
    assert client.post("/auth/login", data={"username": email, "password": "wrong"}).status_code == 401
    assert db_scalar(q, e=email) == before + 1

    unknown = f"nobody.{uuid.uuid4().hex[:6]}@nowhere.tn"
    client.post("/auth/login", data={"username": unknown, "password": "x"})
    assert db_scalar(
        "SELECT COUNT(*) FROM core.audit_log "
        "WHERE action = 'login_failed' AND details->>'email' = :e AND tenant_id IS NULL",
        e=unknown,
    ) == 1


def test_user_events_are_logged_without_passwords(client, auth_headers):
    email = f"test.{uuid.uuid4().hex[:8]}@testmail.tn"
    h = auth_headers(find_user(tenant_id=1, role=roles.COMPANY_ADMIN))
    try:
        r = client.post(
            "/users",
            json={"prenom": "T", "nom": "U", "email": email, "role": "Comptable",
                  "password": "Secret123!"},
            headers=h,
        )
        assert r.status_code == 201
        uid = r.json()["user_id"]
        assert db_scalar(
            "SELECT COUNT(*) FROM core.audit_log WHERE action = 'user_created' "
            "AND details->>'target_email' = :e AND tenant_id = 1", e=email) == 1

        client.patch(f"/users/{uid}",
                     json={"password": "Another123!", "role": "Responsable financier"}, headers=h)
        changed = db_scalar(
            "SELECT details->'changed' FROM core.audit_log WHERE action = 'user_updated' "
            "AND (details->>'target_user_id')::bigint = :u ORDER BY audit_id DESC LIMIT 1", u=uid)
        assert sorted(changed) == ["password", "role"]

        leaked = db_scalar(
            "SELECT COUNT(*) FROM core.audit_log "
            "WHERE details::text ILIKE '%Secret123%' OR details::text ILIKE '%Another123%'")
        assert leaked == 0
    finally:
        db_exec("DELETE FROM core.utilisateurs WHERE lower(email) = lower(:e)", e=email)


def test_account_creation_is_logged(client, auth_headers):
    h = auth_headers(find_user(tenant_id=1, role=roles.COMPANY_ADMIN))
    r = client.post("/accounts", json={"intitule": "AUDIT TEST", "banque": "Test Bank"}, headers=h)
    assert r.status_code == 201
    cid = r.json()["compte_id"]
    try:
        assert db_scalar(
            "SELECT COUNT(*) FROM core.audit_log WHERE action = 'account_created' "
            "AND (details->>'compte_id')::bigint = :c", c=cid) == 1
    finally:
        db_exec("DELETE FROM core.comptes_bancaires WHERE tenant_id = 1 AND compte_id = :c", c=cid)


def test_company_registration_and_suspension_are_logged(client, auth_headers):
    matricule = f"TEST{uuid.uuid4().hex[:8].upper()}"
    email = f"test.{uuid.uuid4().hex[:8]}@testmail.tn"
    try:
        r = client.post("/auth/register-company", json={
            "raison_sociale": "Audit Test SARL", "matricule_fiscal": matricule,
            "admin_prenom": "A", "admin_nom": "B", "admin_email": email,
            "admin_password": "Secret123!"})
        assert r.status_code == 201
        tenant = r.json()["tenant_id"]
        assert db_scalar("SELECT COUNT(*) FROM core.audit_log "
                         "WHERE action = 'company_registered' AND tenant_id = :t", t=tenant) == 1

        ph = auth_headers(find_user(role=roles.PLATFORM_ADMIN))
        client.patch(f"/admin/companies/{tenant}/status", json={"statut": "Suspended"}, headers=ph)
        assert db_scalar("SELECT COUNT(*) FROM core.audit_log "
                         "WHERE action = 'company_status_changed' AND tenant_id = :t", t=tenant) == 1
    finally:
        db_exec("DELETE FROM core.utilisateurs WHERE tenant_id IN "
                "(SELECT tenant_id FROM core.entreprises WHERE matricule_fiscal = :m)", m=matricule)
        db_exec("DELETE FROM core.entreprises WHERE matricule_fiscal = :m", m=matricule)


def test_company_admin_sees_only_own_events(client, auth_headers):
    for tenant in (1, 2):
        h = auth_headers(find_user(tenant_id=tenant, role=roles.COMPANY_ADMIN))
        body = client.get("/audit?page_size=100", headers=h).json()
        assert body["items"]
        assert all(i["tenant_id"] == tenant for i in body["items"])
        assert body["total"] == db_scalar(
            "SELECT COUNT(*) FROM core.audit_log WHERE tenant_id = :t", t=tenant)


def test_action_filter(client, auth_headers):
    h = auth_headers(find_user(tenant_id=1, role=roles.COMPANY_ADMIN))
    body = client.get("/audit?action=login_success&page_size=100", headers=h).json()
    assert body["items"]
    assert all(i["action"] == "login_success" for i in body["items"])


def test_platform_admin_sees_all_companies_and_can_filter(client, auth_headers):
    auth_headers(find_user(tenant_id=1))
    auth_headers(find_user(tenant_id=2))  # each login creates an event
    ph = auth_headers(find_user(role=roles.PLATFORM_ADMIN))
    everything = client.get("/admin/audit?page_size=100", headers=ph).json()
    assert {1, 2} <= {i["tenant_id"] for i in everything["items"]}
    only2 = client.get("/admin/audit?tenant_id=2&page_size=100", headers=ph).json()
    assert only2["items"] and all(i["tenant_id"] == 2 for i in only2["items"])
    assert only2["total"] == db_scalar(
        "SELECT COUNT(*) FROM core.audit_log WHERE tenant_id = 2")


def test_audit_access_control(client, auth_headers):
    accountant = auth_headers(find_user(tenant_id=1, role=roles.ACCOUNTANT))
    admin = auth_headers(find_user(tenant_id=1, role=roles.COMPANY_ADMIN))
    platform = auth_headers(find_user(role=roles.PLATFORM_ADMIN))
    assert client.get("/audit").status_code == 401
    assert client.get("/admin/audit").status_code == 401
    assert client.get("/audit", headers=accountant).status_code == 403
    assert client.get("/audit", headers=platform).status_code == 403
    assert client.get("/admin/audit", headers=admin).status_code == 403