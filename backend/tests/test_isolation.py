from app.core import roles
from tests.conftest import db_account_ids, find_user


def test_accounts_requires_token(client):
    assert client.get("/accounts").status_code == 401


def test_tenant1_sees_only_its_accounts(client, auth_headers):
    r = client.get("/accounts", headers=auth_headers(find_user(tenant_id=1)))
    assert r.status_code == 200
    api_ids = {a["compte_id"] for a in r.json()}
    assert api_ids, "tenant 1 should have accounts"
    assert api_ids == db_account_ids(1)


def test_two_tenants_never_overlap(client, auth_headers):
    ids = {}
    for t in (1, 2):
        r = client.get("/accounts", headers=auth_headers(find_user(tenant_id=t)))
        assert r.status_code == 200
        ids[t] = {a["compte_id"] for a in r.json()}
        assert ids[t], f"tenant {t} should have accounts"
    assert ids[1].isdisjoint(ids[2])


def test_tenant_id_in_query_string_is_ignored(client, auth_headers):
    headers = auth_headers(find_user(tenant_id=1))
    normal = client.get("/accounts", headers=headers).json()
    hacked = client.get("/accounts?tenant_id=2", headers=headers).json()
    assert normal == hacked


def test_every_tenant_gets_only_its_own_data(client, auth_headers):
    """Loop over all 25 companies and compare with the database."""
    for t in range(1, 26):
        r = client.get("/accounts", headers=auth_headers(find_user(tenant_id=t)))
        assert r.status_code == 200
        assert {a["compte_id"] for a in r.json()} == db_account_ids(t), f"leak on tenant {t}"


def test_platform_admin_cannot_read_financial_data(client, auth_headers):
    email = find_user(role=roles.PLATFORM_ADMIN)
    r = client.get("/accounts", headers=auth_headers(email))
    assert r.status_code == 403


def test_all_company_roles_can_read(client, auth_headers):
    for role in (roles.COMPANY_ADMIN, roles.FINANCE_MANAGER, roles.ACCOUNTANT):
        email = find_user(tenant_id=1, role=role)
        if email is None:
            continue
        r = client.get("/accounts", headers=auth_headers(email))
        assert r.status_code == 200, role