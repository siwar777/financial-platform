import pytest
from sqlalchemy import text

from app.core import roles
from app.core.database import SessionLocal
from tests.conftest import find_user


def db_row(query, **params):
    db = SessionLocal()
    try:
        return db.execute(text(query), params).mappings().one()
    finally:
        db.close()


def get(client, auth_headers, tenant, url):
    return client.get(url, headers=auth_headers(find_user(tenant_id=tenant)))


@pytest.mark.parametrize("path", ["/dashboard/summary", "/dashboard/monthly", "/dashboard/by-category"])
def test_requires_token(client, path):
    assert client.get(path).status_code == 401


@pytest.mark.parametrize("path", ["/dashboard/summary", "/dashboard/monthly", "/dashboard/by-category"])
def test_platform_admin_forbidden(client, auth_headers, path):
    email = find_user(role=roles.PLATFORM_ADMIN)
    assert client.get(path, headers=auth_headers(email)).status_code == 403


def test_summary_matches_database(client, auth_headers):
    for t in (1, 2, 13):
        s = get(client, auth_headers, t, "/dashboard/summary").json()
        row = db_row(
            "SELECT COALESCE(SUM(montant_tnd) FILTER (WHERE montant_tnd > 0), 0) AS rev, "
            "COALESCE(-SUM(montant_tnd) FILTER (WHERE montant_tnd < 0), 0) AS exp, COUNT(*) AS n "
            "FROM core.transactions WHERE tenant_id = :t", t=t)
        assert s["revenue"] == pytest.approx(float(row["rev"]), abs=0.01), f"tenant {t}"
        assert s["expenses"] == pytest.approx(float(row["exp"]), abs=0.01), f"tenant {t}"
        assert s["transactions"] == row["n"]


def test_summary_is_consistent(client, auth_headers):
    s = get(client, auth_headers, 1, "/dashboard/summary").json()
    assert s["net_flow"] == pytest.approx(s["revenue"] - s["expenses"], abs=0.01)
    assert s["balance"] == pytest.approx(sum(a["solde"] for a in s["accounts"]), abs=0.01)
    assert s["accounts"]


def test_summary_accounts_belong_to_tenant(client, auth_headers):
    s = get(client, auth_headers, 1, "/dashboard/summary").json()
    ids = [a["compte_id"] for a in s["accounts"]]
    db = SessionLocal()
    try:
        own = db.execute(
            text("SELECT COUNT(*) FROM core.comptes_bancaires "
                 "WHERE tenant_id = 1 AND compte_id = ANY(:ids)"),
            {"ids": ids},
        ).scalar()
    finally:
        db.close()
    assert own == len(ids)


def test_tenant_id_in_query_string_is_ignored(client, auth_headers):
    h = auth_headers(find_user(tenant_id=1))
    normal = client.get("/dashboard/summary", headers=h).json()
    hacked = client.get("/dashboard/summary?tenant_id=2", headers=h).json()
    assert normal == hacked


def test_monthly_sums_equal_summary(client, auth_headers):
    s = get(client, auth_headers, 1, "/dashboard/summary").json()
    m = get(client, auth_headers, 1, "/dashboard/monthly").json()
    assert m
    assert [x["month"] for x in m] == sorted(x["month"] for x in m)
    assert sum(x["revenue"] for x in m) == pytest.approx(s["revenue"], abs=0.05)
    assert sum(x["expenses"] for x in m) == pytest.approx(s["expenses"], abs=0.05)


def test_date_filter_restricts_months(client, auth_headers):
    m = get(client, auth_headers, 1,
            "/dashboard/monthly?date_from=2026-01-01&date_to=2026-03-31").json()
    assert m
    assert all("2026-01" <= x["month"] <= "2026-03" for x in m)


def test_invalid_date_range_is_rejected(client, auth_headers):
    r = get(client, auth_headers, 1, "/dashboard/summary?date_from=2026-05-01&date_to=2026-01-01")
    assert r.status_code == 400


def test_by_category_totals_and_percentages(client, auth_headers):
    s = get(client, auth_headers, 1, "/dashboard/summary").json()
    c = get(client, auth_headers, 1, "/dashboard/by-category?type=debit").json()
    assert c["categories"]
    assert c["total"] == pytest.approx(s["expenses"], abs=0.05)
    assert sum(x["percent"] for x in c["categories"]) == pytest.approx(100, abs=0.5)
    totals = [x["total"] for x in c["categories"]]
    assert totals == sorted(totals, reverse=True)


def test_by_category_credit(client, auth_headers):
    s = get(client, auth_headers, 1, "/dashboard/summary").json()
    c = get(client, auth_headers, 1, "/dashboard/by-category?type=credit").json()
    assert c["total"] == pytest.approx(s["revenue"], abs=0.05)


def test_by_category_invalid_type(client, auth_headers):
    assert get(client, auth_headers, 1, "/dashboard/by-category?type=x").status_code == 422