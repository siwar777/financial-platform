import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from app.core import roles
from app.core.database import SessionLocal
from app.main import app
from app.core.config import settings

settings.RATE_LIMIT_ENABLED = False

PASSWORD = "Test1234!"  # set for every user on the local test database


@pytest.fixture(scope="session")
def client():
    return TestClient(app)


def find_user(tenant_id=None, role=None):
    """Return the email of a user, looked up in the database."""
    db = SessionLocal()
    try:
        if tenant_id is None:
            q = "SELECT email FROM core.utilisateurs WHERE tenant_id IS NULL AND role = :role LIMIT 1"
            params = {"role": role}
        elif role:
            q = ("SELECT email FROM core.utilisateurs "
                 "WHERE tenant_id = :t AND role = :role AND statut = 'Actif' LIMIT 1")
            params = {"t": tenant_id, "role": role}
        else:
            q = "SELECT email FROM core.utilisateurs WHERE tenant_id = :t AND statut = 'Actif' LIMIT 1"
            params = {"t": tenant_id}
        return db.execute(text(q), params).scalar()
    finally:
        db.close()


def db_account_ids(tenant_id):
    db = SessionLocal()
    try:
        rows = db.execute(
            text("SELECT compte_id FROM core.comptes_bancaires WHERE tenant_id = :t"),
            {"t": tenant_id},
        ).all()
        return {r[0] for r in rows}
    finally:
        db.close()


@pytest.fixture(scope="session")
def auth_headers(client):
    """Returns a function: auth_headers(email) -> {"Authorization": "Bearer ..."}"""
    def _login(email):
        r = client.post("/auth/login", data={"username": email, "password": PASSWORD})
        assert r.status_code == 200, f"login failed for {email}: {r.text}"
        return {"Authorization": f"Bearer {r.json()['access_token']}"}
    return _login