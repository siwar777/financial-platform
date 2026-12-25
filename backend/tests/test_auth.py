from datetime import datetime, timedelta, timezone

import jwt

from app.core.config import settings
from tests.conftest import PASSWORD, find_user


def make_token(secret, expires_in_minutes=30, **extra):
    now = datetime.now(timezone.utc)
    payload = {
        "sub": "1", "tenant_id": 1, "role": "Administrateur d'entreprise",
        "iat": now, "exp": now + timedelta(minutes=expires_in_minutes),
    }
    payload.update(extra)
    return jwt.encode(payload, secret, algorithm=settings.JWT_ALGORITHM)


def test_login_success(client):
    email = find_user(tenant_id=1)
    r = client.post("/auth/login", data={"username": email, "password": PASSWORD})
    assert r.status_code == 200
    assert r.json()["token_type"] == "bearer"


def test_login_wrong_password(client):
    email = find_user(tenant_id=1)
    r = client.post("/auth/login", data={"username": email, "password": "wrong"})
    assert r.status_code == 401


def test_login_unknown_email_same_message(client):
    email = find_user(tenant_id=1)
    wrong_pw = client.post("/auth/login", data={"username": email, "password": "wrong"})
    unknown = client.post("/auth/login", data={"username": "nobody@nowhere.tn", "password": "x"})
    assert unknown.status_code == 401
    # same message: nobody can learn which emails exist
    assert unknown.json() == wrong_pw.json()


def test_me_without_token(client):
    assert client.get("/auth/me").status_code == 401


def test_me_with_valid_token(client, auth_headers):
    r = client.get("/auth/me", headers=auth_headers(find_user(tenant_id=1)))
    assert r.status_code == 200
    assert r.json()["tenant_id"] == 1


def test_token_signed_with_wrong_secret_is_rejected(client):
    token = make_token("not-the-real-secret")
    r = client.get("/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert r.status_code == 401


def test_expired_token_is_rejected(client):
    token = make_token(settings.JWT_SECRET, expires_in_minutes=-5)
    r = client.get("/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert r.status_code == 401


def test_garbage_token_is_rejected(client):
    r = client.get("/auth/me", headers={"Authorization": "Bearer abc.def.ghi"})
    assert r.status_code == 401