import pytest
from pydantic import ValidationError

from app.core.config import Settings, settings
from app.core.rate_limit import reset_rate_limits
from tests.conftest import find_user


@pytest.fixture
def limits_on():
    settings.RATE_LIMIT_ENABLED = True
    reset_rate_limits()
    yield
    settings.RATE_LIMIT_ENABLED = False
    reset_rate_limits()


def test_security_headers_are_present(client):
    r = client.get("/health")
    assert r.status_code == 200
    assert r.headers["x-content-type-options"] == "nosniff"
    assert r.headers["x-frame-options"] == "DENY"
    assert r.headers["referrer-policy"] == "no-referrer"
    assert r.headers["cache-control"] == "no-store"


def test_cors_allows_only_configured_origins(client):
    allowed = settings.cors_origin_list[0]
    ok = client.options("/auth/login", headers={
        "Origin": allowed, "Access-Control-Request-Method": "POST"})
    assert ok.status_code == 200
    assert ok.headers["access-control-allow-origin"] == allowed

    bad = client.options("/auth/login", headers={
        "Origin": "https://evil.example", "Access-Control-Request-Method": "POST"})
    assert "access-control-allow-origin" not in bad.headers


def test_company_count_endpoint_is_gone(client):
    assert client.get("/health/companies").status_code == 404


def test_login_is_rate_limited(client, limits_on):
    for _ in range(10):
        r = client.post("/auth/login", data={"username": "nobody@nowhere.tn", "password": "x"})
        assert r.status_code == 401
    blocked = client.post("/auth/login", data={"username": "nobody@nowhere.tn", "password": "x"})
    assert blocked.status_code == 429
    assert int(blocked.headers["retry-after"]) >= 1
    # the limit applies to the address, even with correct credentials
    good = client.post("/auth/login", data={"username": find_user(tenant_id=1), "password": "Test1234!"})
    assert good.status_code == 429


def test_registration_is_rate_limited(client, limits_on):
    body = {  # an existing email: every attempt is refused with 409 and writes nothing
        "raison_sociale": "Rate Test SARL", "matricule_fiscal": "RATE-TEST-0001",
        "admin_prenom": "A", "admin_nom": "B",
        "admin_email": find_user(tenant_id=1), "admin_password": "Secret123!",
    }
    for _ in range(5):
        assert client.post("/auth/register-company", json=body).status_code == 409
    assert client.post("/auth/register-company", json=body).status_code == 429


def test_production_rejects_weak_secret():
    base = {"DATABASE_URL": "postgresql+psycopg2://u:p@localhost:5433/db"}
    with pytest.raises(ValidationError):
        Settings(**base, JWT_SECRET="short", ENVIRONMENT="production")
    with pytest.raises(ValidationError):
        Settings(**base, JWT_SECRET="change-me-" + "x" * 40, ENVIRONMENT="production")
    assert Settings(**base, JWT_SECRET="a" * 48, ENVIRONMENT="production").ENVIRONMENT == "production"