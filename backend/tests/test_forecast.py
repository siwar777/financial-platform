from app.core import roles
from tests.conftest import find_user


def test_requires_token(client):
    assert client.get("/forecast").status_code == 401


def test_accountant_is_refused(client, auth_headers):
    email = find_user(tenant_id=1, role=roles.ACCOUNTANT)
    assert client.get("/forecast", headers=auth_headers(email)).status_code == 403


def test_horizons_are_consistent(client, auth_headers):
    email = find_user(tenant_id=1, role=roles.FINANCE_MANAGER)
    body = client.get("/forecast", headers=auth_headers(email)).json()
    assert [h["days"] for h in body["horizons"]] == [30, 60, 90]
    for h in body["horizons"]:
        expected = body["balance"] + h["money_in"] - h["money_out"]
        assert abs(h["balance"] - expected) < 0.01
        assert h["low"] <= h["balance"] <= h["high"]
