"""Tests rapides du module de prévision (données synthétiques).
Lancer depuis ml/forecasting :  python -m pytest test_forecast.py -v
"""
import numpy as np
import pandas as pd
import pytest

from forecast import HORIZON, entrainer, prevoir, resume_30_60_90, serie_hebdo


def fausses_transactions(tenants=(1, 2, 3), semaines=60, graine=0):
    rng = np.random.default_rng(graine)
    jours = pd.date_range("2025-01-05", periods=7 * semaines, freq="D")   # commence un dimanche
    lignes = []
    for t in tenants:
        for d in jours:
            if rng.random() < 0.6:
                lignes.append(dict(tenant_id=t, date_operation=d, categorie="Vente",
                                   montant_tnd=float(rng.uniform(500, 3000) * t)))
            if rng.random() < 0.5:
                lignes.append(dict(tenant_id=t, date_operation=d, categorie="Achat",
                                   montant_tnd=-float(rng.uniform(300, 2000) * t)))
    return pd.DataFrame(lignes)


def test_virements_internes_exclus():
    tx = pd.DataFrame({"date_operation": pd.date_range("2025-01-05", periods=14),
                       "montant_tnd": 100.0, "categorie": "Virement interne"})
    assert serie_hebdo(tx, "entrees").sum() == 0


def test_prevision_13_semaines_positive():
    tx = fausses_transactions()
    bundle = entrainer(tx, "entrees")
    p = prevoir(bundle, tx[tx.tenant_id == 1])
    assert len(p) == HORIZON
    assert (p >= 0).all()
    assert set(resume_30_60_90(p)) == {"30j", "60j", "90j"}


def test_historique_insuffisant():
    tx = fausses_transactions(semaines=60)
    bundle = entrainer(tx, "entrees")
    court = tx[(tx.tenant_id == 1) & (tx.date_operation < "2025-02-10")]
    with pytest.raises(ValueError):
        prevoir(bundle, court)


def test_prevision_ne_depend_que_du_passe():
    """Deux historiques identiques jusqu'à une date => mêmes prévisions (aucune fuite du futur)."""
    tx = fausses_transactions()
    bundle = entrainer(tx, "entrees")
    t1 = tx[tx.tenant_id == 1]
    coupe = t1[t1.date_operation <= t1.date_operation.min() + pd.Timedelta(days=7 * 40 - 1)]
    p1 = prevoir(bundle, coupe)
    autre = pd.concat([coupe, pd.DataFrame({"tenant_id": [1], "date_operation": [pd.Timestamp("2030-01-01")],
                                            "categorie": ["Vente"], "montant_tnd": [1e9]})])
    p2 = prevoir(bundle, autre.query("date_operation <= @coupe.date_operation.max()"))
    pd.testing.assert_series_equal(p1, p2)