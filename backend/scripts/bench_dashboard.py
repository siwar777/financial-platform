"""Dashboard speed test: 100,000 transactions in ONE company (criterion: under 3 seconds).

Run from backend/ with the venv active:   python -m scripts.bench_dashboard
It creates a temporary company and deletes it at the end.
"""
import time
import uuid

from fastapi.testclient import TestClient
from sqlalchemy import text

from app.core import roles
from app.core.config import settings
from app.core.database import SessionLocal
from app.core.security import hash_password
from app.main import app

N = 100_000
LIMIT_SECONDS = 3.0
settings.RATE_LIMIT_ENABLED = False

INSERT_ROWS = """
INSERT INTO core.transactions
 (tenant_id, compte_id, date_operation, heure_operation, date_valeur, reference_bancaire,
  libelle, montant_tnd, sens, categorie, mode_paiement, contrepartie,
  solde_apres_operation_tnd, anomalie_injectee)
SELECT :t, :c, DATE '2025-01-01' + (g % 700), TIME '12:00', DATE '2025-01-01' + (g % 700),
       'BENCH-' || g, 'OPERATION ' || g,
       CASE WHEN g % 3 = 0 THEN 1500.000 + (g % 50) ELSE -(300.000 + (g % 90)) END,
       CASE WHEN g % 3 = 0 THEN 'Credit' ELSE 'Debit' END,
       (ARRAY['Salaires','Loyer','Fournisseurs','Ventes','Impots','Energie'])[1 + g % 6],
       'Virement', 'Bench', 1000, false
FROM generate_series(1, :n) AS g
"""


def measure(client, headers, url, runs=3):
    client.get(url, headers=headers)  # warm-up
    worst = 0.0
    for _ in range(runs):
        start = time.perf_counter()
        r = client.get(url, headers=headers)
        worst = max(worst, time.perf_counter() - start)
        assert r.status_code == 200, (url, r.status_code, r.text[:200])
    return worst


def main():
    db = SessionLocal()
    email = f"bench.{uuid.uuid4().hex[:8]}@testmail.tn"
    password = "Bench1234!"
    tenant_id = None
    try:
        tenant_id = db.execute(
            text("INSERT INTO core.entreprises (raison_sociale, matricule_fiscal, devise, "
                 "date_inscription_plateforme, statut) "
                 "VALUES ('BENCH SARL', :m, 'TND', CURRENT_DATE, 'Active') RETURNING tenant_id"),
            {"m": f"BENCH{uuid.uuid4().hex[:8].upper()}"},
        ).scalar_one()
        db.execute(
            text("INSERT INTO core.utilisateurs (tenant_id, prenom, nom, email, role, statut, "
                 "date_creation, mot_de_passe_hash) "
                 "VALUES (:t, 'Bench', 'Mark', :e, :r, 'Actif', CURRENT_DATE, :h)"),
            {"t": tenant_id, "e": email, "r": roles.COMPANY_ADMIN, "h": hash_password(password)},
        )
        account_id = db.execute(
            text("INSERT INTO core.comptes_bancaires (tenant_id, intitule, banque, devise, "
                 "type_compte, date_ouverture, solde_initial, decouvert_autorise, statut) "
                 "VALUES (:t, 'BENCH', 'Bench Bank', 'TND', 'Compte courant', "
                 "DATE '2025-01-01', 1000, 0, 'Actif') RETURNING compte_id"),
            {"t": tenant_id},
        ).scalar_one()
        print(f"Inserting {N:,} transactions...")
        db.execute(text(INSERT_ROWS), {"t": tenant_id, "c": account_id, "n": N})
        db.commit()
        db.execute(text("ANALYZE core.transactions"))
        db.commit()

        client = TestClient(app)
        login = client.post("/auth/login", data={"username": email, "password": password})
        assert login.status_code == 200, login.text
        headers = {"Authorization": f"Bearer {login.json()['access_token']}"}

        summary = client.get("/dashboard/summary", headers=headers).json()
        assert summary["transactions"] == N, summary["transactions"]

        urls = [
            "/dashboard/summary",
            "/dashboard/monthly",
            "/dashboard/monthly?date_from=2025-06-01&date_to=2025-12-31",
            "/dashboard/by-category?type=debit",
            "/dashboard/by-category?type=credit",
            "/transactions?page=1&page_size=20",
            "/transactions?search=operation&page_size=100",
            "/transactions?type=debit&amount_min=300&sort_by=amount",
        ]
        print(f"\n{'endpoint':<62}{'worst of 3':>12}")
        slow = False
        for url in urls:
            worst = measure(client, headers, url)
            verdict = "OK" if worst < LIMIT_SECONDS else "TOO SLOW"
            slow = slow or worst >= LIMIT_SECONDS
            print(f"{url:<62}{worst:>9.3f} s  {verdict}")
        print("\nRESULT:", "FAILED (some endpoints over 3 s)" if slow else f"PASSED with {N:,} transactions")
    finally:
        db.rollback()
        if tenant_id is not None:
            for q in (
                "DELETE FROM core.transactions WHERE tenant_id = :t",
                "DELETE FROM core.comptes_bancaires WHERE tenant_id = :t",
                "DELETE FROM core.audit_log WHERE tenant_id = :t",
                "DELETE FROM core.utilisateurs WHERE tenant_id = :t",
                "DELETE FROM core.entreprises WHERE tenant_id = :t",
            ):
                db.execute(text(q), {"t": tenant_id})
            db.commit()
        db.close()


if __name__ == "__main__":
    main()