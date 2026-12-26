"""Runs without a database: the user and the rows are substituted."""
from datetime import date

import pytest

from app.core.database import get_db
from app.core.deps import CurrentUser, get_tenant_user
from app.main import app


def row(i, label, amount, hour="10:00"):
    return {"transaction_id": i, "date_operation": date(2026, 3, i), "heure_operation": hour,
            "libelle": label, "montant_tnd": amount, "categorie": "Divers / Non classé"}


class FakeDb:
    def __init__(self, rows):
        self.rows, self.params = rows, None

    def execute(self, _query, params):
        self.params = params
        return self

    def mappings(self):
        return self

    def all(self):
        return self.rows


@pytest.fixture
def use_rows():
    def _use(rows):
        db = FakeDb(rows)
        app.dependency_overrides[get_db] = lambda: db
        app.dependency_overrides[get_tenant_user] = lambda: CurrentUser(1, 7, "test")
        return db
    yield _use
    app.dependency_overrides.clear()


def test_requires_token(client):
    assert client.get("/anomalies").status_code == 401


def test_lists_with_severity_and_filters(client, use_rows):
    db = use_rows([row(1, "VIR EMIS INCONNU", -9000), row(2, "CARTE CAFE", -20, "03:00"),
                   row(3, "CARTE LIBRAIRIE", -30)])
    body = client.get("/anomalies").json()
    assert db.params == {"t": 7}
    assert [a["transaction_id"] for a in body["items"]] == [2, 1]
    assert body["counts"] == {"Élevée": 1, "Moyenne": 0, "Faible": 1}
    high = client.get("/anomalies", params={"gravite": "Élevée"}).json()
    assert high["total"] == 1 and high["items"][0]["transaction_id"] == 1


def test_company_without_transactions(client, use_rows):
    use_rows([])
    assert client.get("/anomalies").json()["items"] == []
