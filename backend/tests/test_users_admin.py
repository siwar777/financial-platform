import uuid

import pytest
from sqlalchemy import text

from app.core import roles
from app.core.database import SessionLocal
from tests.conftest import find_user

NEW_PASSWORD = "Secret123!"


def rnd_email():
    return f"test.{uuid.uuid4().hex[:8]}@testmail.tn"


def db_exec(query, **params):
    db = SessionLocal()
    try:
        result = db.execute(text(query), params)
        value = result.scalar() if result.returns_rows else None
        db.commit()
        return value
    finally:
        db.close()


@pytest.fixture
def cleanup():
    """Collects what a test creates and deletes it afterwards."""
    created = {"emails": [], "matricules": []}
    yield created
    for m in created["matricules"]:
        db_exec("DELETE FROM core.utilisateurs WHERE tenant_id IN "
                "(SELECT tenant_id FROM core.entreprises WHERE matricule_fiscal = :m)", m=m)
        db_exec("DELETE FROM core.entreprises WHERE matricule_fiscal = :m", m=m)
    for e in created["emails"]:
        db_exec("DELETE FROM core.utilisateurs WHERE lower(email) = lower(:e)", e=e)


def admin_headers(auth_headers):
    return auth_headers(find_user(tenant_id=1, role=roles.COMPANY_ADMIN))


def platform_headers(auth_headers):
    return auth_headers(find_user(role=roles.PLATFORM_ADMIN))


def new_user_body(email, role="Comptable"):
    return {"prenom": "Test", "nom": "User", "email": email, "role": role,
            "password": NEW_PASSWORD}


def company_body(matricule, admin_email):
    return {"raison_sociale": "Test Company SARL", "matricule_fiscal": matricule,
            "secteur_activite": "Services", "admin_prenom": "Test", "admin_nom": "Owner",
            "admin_email": admin_email, "admin_password": NEW_PASSWORD}


def login(client, email, password=NEW_PASSWORD):
    return client.post("/auth/login", data={"username": email, "password": password})


# ---------- /users (company admin) ----------

def test_users_requires_token(client):
    assert client.get("/users").status_code == 401


@pytest.mark.parametrize("role", [roles.FINANCE_MANAGER, roles.ACCOUNTANT, roles.PLATFORM_ADMIN])
def test_users_forbidden_for_other_roles(client, auth_headers, role):
    tenant = None if role == roles.PLATFORM_ADMIN else 1
    email = find_user(tenant_id=tenant, role=role)
    assert client.get("/users", headers=auth_headers(email)).status_code == 403


def test_list_users_only_own_company(client, auth_headers):
    r = client.get("/users", headers=admin_headers(auth_headers))
    assert r.status_code == 200
    assert len(r.json()) == db_exec("SELECT COUNT(*) FROM core.utilisateurs WHERE tenant_id = 1")
    assert all("mot_de_passe_hash" not in u for u in r.json())


def test_create_user_ignores_tenant_id_in_body(client, auth_headers, cleanup):
    email = rnd_email()
    cleanup["emails"].append(email)
    body = new_user_body(email)
    body["tenant_id"] = 2  # must be ignored
    r = client.post("/users", json=body, headers=admin_headers(auth_headers))
    assert r.status_code == 201
    assert db_exec("SELECT tenant_id FROM core.utilisateurs WHERE email = :e", e=email) == 1
    assert login(client, email).status_code == 200


def test_create_user_duplicate_email(client, auth_headers):
    existing = find_user(tenant_id=2)
    r = client.post("/users", json=new_user_body(existing), headers=admin_headers(auth_headers))
    assert r.status_code == 409


def test_create_user_validation(client, auth_headers):
    h = admin_headers(auth_headers)
    weak = new_user_body(rnd_email())
    weak["password"] = "short1"
    assert client.post("/users", json=weak, headers=h).status_code == 422
    no_digit = new_user_body(rnd_email())
    no_digit["password"] = "onlyletters"
    assert client.post("/users", json=no_digit, headers=h).status_code == 422
    bad_role = new_user_body(rnd_email(), role="Administrateur de la plateforme")
    assert client.post("/users", json=bad_role, headers=h).status_code == 422


def test_cannot_modify_other_company_user(client, auth_headers):
    other = db_exec("SELECT user_id FROM core.utilisateurs WHERE tenant_id = 2 LIMIT 1")
    r = client.patch(f"/users/{other}", json={"statut": "Inactif"},
                     headers=admin_headers(auth_headers))
    assert r.status_code == 404
    assert db_exec("SELECT statut FROM core.utilisateurs WHERE user_id = :i", i=other) == "Actif"


def test_last_admin_cannot_be_demoted_or_deactivated(client, auth_headers):
    admins = db_exec("SELECT COUNT(*) FROM core.utilisateurs "
                     "WHERE tenant_id = 1 AND role = :r AND statut = 'Actif'",
                     r=roles.COMPANY_ADMIN)
    if admins != 1:
        pytest.skip("tenant 1 does not have exactly one active admin")
    me = db_exec("SELECT user_id FROM core.utilisateurs "
                 "WHERE tenant_id = 1 AND role = :r AND statut = 'Actif'", r=roles.COMPANY_ADMIN)
    h = admin_headers(auth_headers)
    try:
        assert client.patch(f"/users/{me}", json={"role": "Comptable"}, headers=h).status_code == 400
        assert client.patch(f"/users/{me}", json={"statut": "Inactif"}, headers=h).status_code == 400
    finally:  # safety net: restore the admin even if the protection failed
        db_exec("UPDATE core.utilisateurs SET role = :r, statut = 'Actif' WHERE user_id = :i",
                r=roles.COMPANY_ADMIN, i=me)


def test_update_role_and_password(client, auth_headers, cleanup):
    email = rnd_email()
    cleanup["emails"].append(email)
    h = admin_headers(auth_headers)
    uid = client.post("/users", json=new_user_body(email), headers=h).json()["user_id"]
    r = client.patch(f"/users/{uid}",
                     json={"role": "Responsable financier", "password": "Another123!"}, headers=h)
    assert r.status_code == 200
    assert r.json()["role"] == "Responsable financier"
    assert login(client, email, "Another123!").status_code == 200
    assert login(client, email, NEW_PASSWORD).status_code == 401


def test_deactivated_user_loses_access_immediately(client, auth_headers, cleanup):
    email = rnd_email()
    cleanup["emails"].append(email)
    h = admin_headers(auth_headers)
    uid = client.post("/users", json=new_user_body(email), headers=h).json()["user_id"]
    token = login(client, email).json()["access_token"]
    user_h = {"Authorization": f"Bearer {token}"}
    assert client.get("/accounts", headers=user_h).status_code == 200
    assert client.patch(f"/users/{uid}", json={"statut": "Inactif"}, headers=h).status_code == 200
    assert client.get("/accounts", headers=user_h).status_code == 403  # old token is dead
    assert login(client, email).status_code == 401


# ---------- /admin (platform admin) ----------

def test_admin_companies_list(client, auth_headers):
    r = client.get("/admin/companies", headers=platform_headers(auth_headers))
    assert r.status_code == 200
    assert len(r.json()) == db_exec("SELECT COUNT(*) FROM core.entreprises")
    assert {"tenant_id", "raison_sociale", "statut", "users"} <= set(r.json()[0])


def test_admin_companies_forbidden_for_company_roles(client, auth_headers):
    assert client.get("/admin/companies").status_code == 401
    assert client.get("/admin/companies", headers=admin_headers(auth_headers)).status_code == 403


def test_company_status_validation(client, auth_headers):
    ph = platform_headers(auth_headers)
    assert client.patch("/admin/companies/999999/status", json={"statut": "Suspended"},
                        headers=ph).status_code == 404
    assert client.patch("/admin/companies/1/status", json={"statut": "Deleted"},
                        headers=ph).status_code == 422


# ---------- company registration and suspension ----------

def test_register_company_then_suspend_and_reactivate(client, auth_headers, cleanup):
    matricule = f"TEST{uuid.uuid4().hex[:8].upper()}"
    email = rnd_email()
    cleanup["matricules"].append(matricule)
    cleanup["emails"].append(email)

    r = client.post("/auth/register-company", json=company_body(matricule, email))
    assert r.status_code == 201
    tenant = r.json()["tenant_id"]
    assert tenant > 25

    ok = login(client, email)
    assert ok.status_code == 200
    token_h = {"Authorization": f"Bearer {ok.json()['access_token']}"}
    assert client.get("/accounts", headers=token_h).json() == []  # sees nothing of other companies

    ph = platform_headers(auth_headers)
    url = f"/admin/companies/{tenant}/status"
    assert client.patch(url, json={"statut": "Suspended"}, headers=ph).status_code == 200
    assert client.get("/accounts", headers=token_h).status_code == 403  # old token is dead
    assert login(client, email).status_code == 403

    assert client.patch(url, json={"statut": "Active"}, headers=ph).status_code == 200
    assert login(client, email).status_code == 200


def test_register_company_duplicates(client, cleanup):
    matricule = f"TEST{uuid.uuid4().hex[:8].upper()}"
    email = rnd_email()
    cleanup["matricules"].append(matricule)
    cleanup["emails"].append(email)
    assert client.post("/auth/register-company",
                       json=company_body(matricule, email)).status_code == 201
    # same tax id
    assert client.post("/auth/register-company",
                       json=company_body(matricule, rnd_email())).status_code == 409
    # same admin email
    other_matricule = f"TEST{uuid.uuid4().hex[:8].upper()}"
    assert client.post("/auth/register-company",
                       json=company_body(other_matricule, email)).status_code == 409
    # email of an existing user of another company
    assert client.post("/auth/register-company",
                       json=company_body(other_matricule, find_user(tenant_id=1))).status_code == 409