from sqlalchemy import text

from app.core import roles
from app.core.database import SessionLocal
from tests.conftest import db_account_ids, find_user


def db_scalar(query, **params):
    db = SessionLocal()
    try:
        return db.execute(text(query), params).scalar()
    finally:
        db.close()


def get(client, auth_headers, tenant, url):
    return client.get(url, headers=auth_headers(find_user(tenant_id=tenant)))


def test_requires_token(client):
    assert client.get("/transactions").status_code == 401


def test_platform_admin_forbidden(client, auth_headers):
    email = find_user(role=roles.PLATFORM_ADMIN)
    assert client.get("/transactions", headers=auth_headers(email)).status_code == 403


def test_total_matches_database_for_several_tenants(client, auth_headers):
    for t in (1, 2, 13, 25):
        r = get(client, auth_headers, t, "/transactions?page_size=5")
        assert r.status_code == 200
        expected = db_scalar(
            "SELECT COUNT(*) FROM core.transactions WHERE tenant_id = :t", t=t
        )
        assert r.json()["total"] == expected, f"tenant {t}"


def test_returned_rows_belong_to_the_tenant(client, auth_headers):
    r = get(client, auth_headers, 1, "/transactions?page_size=100")
    ids = [x["transaction_id"] for x in r.json()["items"]]
    assert ids
    own = db_scalar(
        "SELECT COUNT(*) FROM core.transactions "
        "WHERE tenant_id = 1 AND transaction_id = ANY(:ids)",
        ids=ids,
    )
    assert own == len(ids)


def test_tenant_id_in_query_string_is_ignored(client, auth_headers):
    h = auth_headers(find_user(tenant_id=1))
    normal = client.get("/transactions?page_size=10", headers=h).json()
    hacked = client.get("/transactions?page_size=10&tenant_id=2", headers=h).json()
    assert normal == hacked


def test_other_tenants_account_returns_nothing(client, auth_headers):
    foreign = next(iter(db_account_ids(2)))
    r = get(client, auth_headers, 1, f"/transactions?account_id={foreign}")
    assert r.status_code == 200
    assert r.json()["total"] == 0
    assert r.json()["items"] == []


def test_page_size_is_capped(client, auth_headers):
    r = get(client, auth_headers, 1, "/transactions?page_size=1000")
    assert r.status_code == 422


def test_pagination_pages_do_not_overlap(client, auth_headers):
    h = auth_headers(find_user(tenant_id=1))
    p1 = client.get("/transactions?page=1&page_size=5", headers=h).json()
    p2 = client.get("/transactions?page=2&page_size=5", headers=h).json()
    ids1 = {x["transaction_id"] for x in p1["items"]}
    ids2 = {x["transaction_id"] for x in p2["items"]}
    assert len(ids1) == 5 and len(ids2) == 5
    assert ids1.isdisjoint(ids2)


def test_date_filter(client, auth_headers):
    r = get(client, auth_headers, 1,
            "/transactions?date_from=2026-01-01&date_to=2026-03-31&page_size=100")
    assert r.status_code == 200
    for x in r.json()["items"]:
        assert "2026-01-01" <= x["date_operation"] <= "2026-03-31"


def test_type_filter(client, auth_headers):
    debit = get(client, auth_headers, 1, "/transactions?type=debit&page_size=100").json()
    credit = get(client, auth_headers, 1, "/transactions?type=credit&page_size=100").json()
    assert debit["items"] and credit["items"]
    assert all(x["montant_tnd"] < 0 for x in debit["items"])
    assert all(x["montant_tnd"] > 0 for x in credit["items"])


def test_amount_filter_uses_absolute_value(client, auth_headers):
    r = get(client, auth_headers, 1,
            "/transactions?amount_min=1000&amount_max=5000&page_size=100")
    for x in r.json()["items"]:
        assert 1000 <= abs(x["montant_tnd"]) <= 5000


def test_search_filter(client, auth_headers):
    r = get(client, auth_headers, 1, "/transactions?search=tva&page_size=100")
    items = r.json()["items"]
    assert items
    for x in items:
        blob = " ".join(str(x[k] or "") for k in ("libelle", "contrepartie", "reference_bancaire"))
        assert "tva" in blob.lower()


def test_sort_by_amount_ascending(client, auth_headers):
    r = get(client, auth_headers, 1, "/transactions?sort_by=amount&order=asc&page_size=50")
    amounts = [x["montant_tnd"] for x in r.json()["items"]]
    assert amounts == sorted(amounts)


def test_invalid_sort_is_rejected(client, auth_headers):
    r = get(client, auth_headers, 1, "/transactions?sort_by=libelle;DROP TABLE x")
    assert r.status_code == 422


def test_sql_injection_in_search_is_harmless(client, auth_headers):
    r = get(client, auth_headers, 1, "/transactions?search=' OR 1=1 --")
    assert r.status_code == 200
    assert r.json()["total"] == 0


def test_categories_only_for_own_company(client, auth_headers):
    r = get(client, auth_headers, 1, "/transactions/categories")
    assert r.status_code == 200
    db = SessionLocal()
    try:
        rows = db.execute(text(
            "SELECT DISTINCT categorie FROM core.transactions "
            "WHERE tenant_id = 1 AND categorie IS NOT NULL ORDER BY categorie"
        )).all()
    finally:
        db.close()
    assert r.json() == [x[0] for x in rows]