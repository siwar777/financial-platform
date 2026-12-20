import uuid

import pytest
from sqlalchemy import text

from app.core import roles
from app.core.database import SessionLocal
from tests.conftest import find_user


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
def account(client, auth_headers):
    """A temporary account (initial balance 1000) in company 1, deleted after the test."""
    headers = auth_headers(find_user(tenant_id=1, role=roles.COMPANY_ADMIN))
    r = client.post(
        "/accounts",
        json={"intitule": "TEST ACCOUNT", "banque": "Test Bank", "solde_initial": 1000},
        headers=headers,
    )
    assert r.status_code == 201, r.text
    account_id = r.json()["compte_id"]
    yield {"id": account_id, "headers": headers}
    db_exec("DELETE FROM core.transactions WHERE tenant_id = 1 AND compte_id = :c", c=account_id)
    db_exec("DELETE FROM core.comptes_bancaires WHERE tenant_id = 1 AND compte_id = :c", c=account_id)


def statement(u, extra=""):
    return (
        "date_operation,heure_operation,libelle,montant_tnd,reference_bancaire\n"
        f"2026-01-05,09:00:00,VIREMENT CLIENT A,2500.000,TREF-{u}-1\n"
        f"2026-01-06,,LOYER JANVIER,-800.500,TREF-{u}-2\n"
        f"2026-01-06,10:30:00,FRAIS BANCAIRES,-12.250,TREF-{u}-3\n" + extra
    ).encode()


def upload(client, headers, account_id, content, dry_run, filename="statement.csv"):
    flag = "true" if dry_run else "false"
    return client.post(
        f"/imports/transactions?account_id={account_id}&dry_run={flag}",
        files={"file": (filename, content, "text/csv")},
        headers=headers,
    )


def count_transactions(account_id):
    return db_exec("SELECT COUNT(*) FROM core.transactions WHERE compte_id = :c", c=account_id)


# ---------- accounts ----------

def test_created_account_is_visible_only_to_its_company(client, auth_headers, account):
    mine = client.get("/accounts", headers=account["headers"]).json()
    assert account["id"] in {a["compte_id"] for a in mine}
    other = client.get("/accounts", headers=auth_headers(find_user(tenant_id=2))).json()
    assert account["id"] not in {a["compte_id"] for a in other}
    assert db_exec("SELECT tenant_id FROM core.comptes_bancaires WHERE compte_id = :c",
                   c=account["id"]) == 1


def test_accountant_cannot_create_account(client, auth_headers):
    headers = auth_headers(find_user(tenant_id=1, role=roles.ACCOUNTANT))
    r = client.post("/accounts", json={"intitule": "X account", "banque": "Bank"}, headers=headers)
    assert r.status_code == 403


# ---------- import ----------

def test_dry_run_reports_errors_and_writes_nothing(client, account):
    content = statement(uuid.uuid4().hex[:8], "not-a-date,,LIGNE INVALIDE,10.000,\n")
    r = upload(client, account["headers"], account["id"], content, dry_run=True)
    assert r.status_code == 200
    body = r.json()
    assert body["dry_run"] is True
    assert (body["total_rows"], body["valid_rows"], body["rejected_rows"]) == (4, 3, 1)
    assert body["imported"] == 0
    assert body["rejected"][0]["line"] == 5
    assert body["revenue"] == pytest.approx(2500)
    assert body["expenses"] == pytest.approx(812.75)
    assert count_transactions(account["id"]) == 0


def test_real_import_writes_rows_and_chains_balance(client, account):
    r = upload(client, account["headers"], account["id"], statement(uuid.uuid4().hex[:8]), dry_run=False)
    assert r.status_code == 200
    assert r.json()["imported"] == 3

    assert db_exec("SELECT COUNT(*) FROM core.transactions "
                   "WHERE compte_id = :c AND tenant_id = 1", c=account["id"]) == 3
    assert db_exec("SELECT COUNT(*) FROM core.transactions "
                   "WHERE compte_id = :c AND sens = 'Débit'", c=account["id"]) == 2
    last_balance = db_exec(
        "SELECT solde_apres_operation_tnd FROM core.transactions WHERE compte_id = :c "
        "ORDER BY date_operation DESC, transaction_id DESC LIMIT 1", c=account["id"])
    assert float(last_balance) == pytest.approx(1000 + 2500 - 800.5 - 12.25)

    summary = client.get("/dashboard/summary", headers=account["headers"]).json()
    mine = next(a for a in summary["accounts"] if a["compte_id"] == account["id"])
    assert mine["solde"] == pytest.approx(2687.25)

    listed = client.get(f"/transactions?account_id={account['id']}&page_size=10",
                        headers=account["headers"]).json()
    assert listed["total"] == 3


def test_reimporting_the_same_file_is_rejected(client, account):
    content = statement(uuid.uuid4().hex[:8])
    assert upload(client, account["headers"], account["id"], content, dry_run=False).json()["imported"] == 3
    body = upload(client, account["headers"], account["id"], content, dry_run=False).json()
    assert body["imported"] == 0
    assert (body["valid_rows"], body["rejected_rows"]) == (0, 3)
    assert count_transactions(account["id"]) == 3


def test_rows_older_than_the_last_transaction_are_rejected(client, account):
    upload(client, account["headers"], account["id"], statement(uuid.uuid4().hex[:8]), dry_run=False)
    older = b"date_operation,libelle,montant_tnd\n2025-12-31,TROP ANCIEN,-50\n"
    body = upload(client, account["headers"], account["id"], older, dry_run=False).json()
    assert body["imported"] == 0
    assert "before" in body["rejected"][0]["errors"][0]


def test_other_company_cannot_import_into_the_account(client, auth_headers, account):
    other = auth_headers(find_user(tenant_id=2))
    r = upload(client, other, account["id"], statement("x"), dry_run=False)
    assert r.status_code == 404
    assert count_transactions(account["id"]) == 0


def test_import_auth_and_format_checks(client, auth_headers, account):
    url = f"/imports/transactions?account_id={account['id']}"
    assert client.post(url, files={"file": ("a.csv", b"x", "text/csv")}).status_code == 401

    admin = auth_headers(find_user(role=roles.PLATFORM_ADMIN))
    assert upload(client, admin, account["id"], statement("x"), dry_run=True).status_code == 403

    h = account["headers"]
    wrong_ext = upload(client, h, account["id"], statement("x"), dry_run=True, filename="a.txt")
    assert wrong_ext.status_code == 400
    missing = upload(client, h, account["id"], b"date_operation,libelle\n2026-01-01,X\n", dry_run=True)
    assert missing.status_code == 400
    assert "montant_tnd" in missing.json()["detail"]


def test_template_download(client, auth_headers):
    r = client.get("/imports/template", headers=auth_headers(find_user(tenant_id=1)))
    assert r.status_code == 200
    assert r.text.startswith("date_operation")
    assert client.get("/imports/template").status_code == 401