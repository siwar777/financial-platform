"""Prévision de trésorerie (M1) : module réutilisable par le backend.

Principe : on prévoit les ENTRÉES et les SORTIES par semaine, sur 13 semaines
(≈ 90 jours), avec XGBoost. Le solde prévu = solde actuel + cumul (entrées - sorties).

Ce module ne lit AUCUN fichier : il reçoit des DataFrames pandas.
  - transactions : colonnes  date_operation, montant_tnd, (categorie), (tenant_id)
  - factures     : colonnes  date_emission, date_echeance, date_paiement, montant_ttc_tnd, (tenant_id)
                   (factures clients pour les entrées, factures fournisseurs pour les sorties)

Usage rapide :
    modele = entrainer(transactions, cible="entrees", factures=fac_clients, secteurs=secteurs)
    prevision = prevoir(modele, transactions_entreprise, fac_clients_entreprise, secteur="Commerce de détail")
    resume_30_60_90(prevision)

Lancer `python ml/forecasting/forecast.py` évalue les modèles sur le dataset Excel (dev).
"""
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import xgboost as xgb

FREQ = "W-SAT"          # semaines du dimanche au samedi
HORIZON = 13            # 13 semaines ≈ 90 jours
HISTORIQUE_MIN = 8      # semaines d'historique nécessaires
NEUTRE = "Virement interne"
PARAMS_XGB = dict(n_estimators=200, max_depth=3, learning_rate=0.05, subsample=0.8, random_state=42)
VARIABLES_BASE = ["h", "moy8", "semaine", "mois", "secteur"]
VARIABLES_FACTURES = ["retard", "echeances"]


# ---------------------------------------------------------------- séries
def serie_hebdo(transactions, cible="entrees"):
    """Entrées (ou sorties) par semaine, sans virements internes, semaines complètes seulement."""
    t = transactions
    if "categorie" in t.columns:
        t = t[t["categorie"] != NEUTRE]
    montant = t["montant_tnd"].clip(lower=0) if cible == "entrees" else (-t["montant_tnd"]).clip(lower=0)
    jour = montant.groupby(pd.to_datetime(t["date_operation"]).dt.normalize()).sum()
    hebdo = jour.resample(FREQ).sum()
    if jour.index.min().weekday() != 6:     # la 1re semaine ne commence pas un dimanche
        hebdo = hebdo.iloc[1:]
    if jour.index.max().weekday() != 5:     # la dernière semaine n'est pas terminée
        hebdo = hebdo.iloc[:-1]
    return hebdo


def _factures_ouvertes(factures, origine, echelle):
    """Factures connues à l'origine : émises et pas encore payées. Renvoie (jours avant échéance, montants)."""
    if factures is None or len(factures) == 0:
        return np.array([]), np.array([])
    f = factures
    paiement = pd.to_datetime(f["date_paiement"])
    ouvert = f[(pd.to_datetime(f["date_emission"]) <= origine) & (paiement.isna() | (paiement > origine))]
    jours = (pd.to_datetime(ouvert["date_echeance"]) - origine).dt.days.values
    return jours, ouvert["montant_ttc_tnd"].values / echelle


def _code_secteur(secteur, categories):
    return categories.index(secteur) if secteur in categories else -1


def _lignes_entreprise(hebdo, echelle, secteur, factures, entrainement):
    """Tableau (une ligne = une origine et un horizon h) avec des variables calculées sur le passé seulement."""
    y = (hebdo / echelle).values
    dates = hebdo.index
    origines = range(HISTORIQUE_MIN, len(dates)) if entrainement else [len(dates) - 1]
    lignes = []
    for i in origines:
        o = dates[i]
        jours, montants = _factures_ouvertes(factures, o, echelle)
        retard = montants[jours <= 0].sum()
        moy8 = y[i - 7:i + 1].mean()
        for h in range(1, HORIZON + 1):
            j = i + h
            if entrainement and j > len(dates) - 1:      # en entraînement, la cible doit être connue
                continue
            cible = o + pd.Timedelta(days=7 * h)
            lignes.append(dict(origine=o, h=h, cible=cible, y=y[j] if entrainement else np.nan,
                               moy8=moy8, retard=retard,
                               echeances=montants[(jours > 7 * (h - 1)) & (jours <= 7 * h)].sum(),
                               semaine=int(cible.isocalendar()[1]), mois=cible.month, secteur=secteur))
    return pd.DataFrame(lignes)


# ---------------------------------------------------------------- modèle
def entrainer(transactions, cible="entrees", factures=None, secteurs=None):
    """Entraîne UN modèle pour toutes les entreprises.
    transactions et factures doivent contenir la colonne tenant_id.
    secteurs : dict {tenant_id: secteur} (optionnel)."""
    secteurs = secteurs or {}
    categories = sorted(set(secteurs.values()))
    avec = factures is not None
    morceaux = []
    for t, tx in transactions.groupby("tenant_id"):
        hebdo = serie_hebdo(tx, cible)
        if len(hebdo) < HISTORIQUE_MIN + 2 or hebdo.mean() <= 0:
            continue
        fac = factures[factures["tenant_id"] == t] if avec else None
        morceaux.append(_lignes_entreprise(hebdo, hebdo.mean(), _code_secteur(secteurs.get(t), categories), fac, True))
    D = pd.concat(morceaux)
    variables = VARIABLES_BASE + (VARIABLES_FACTURES if avec else [])
    modele = xgb.XGBRegressor(**PARAMS_XGB).fit(D[variables], D["y"])
    return {"modele": modele, "variables": variables, "cible": cible,
            "secteurs": categories, "avec_factures": avec}


def prevoir(bundle, transactions, factures=None, secteur=None):
    """Prévision des 13 prochaines semaines (en TND) pour UNE entreprise. Renvoie une Series indexée par fin de semaine."""
    hebdo = serie_hebdo(transactions, bundle["cible"])
    if len(hebdo) < HISTORIQUE_MIN:
        raise ValueError(f"Historique insuffisant : {len(hebdo)} semaines (minimum {HISTORIQUE_MIN}).")
    echelle = hebdo.mean()
    if echelle <= 0:
        return pd.Series(0.0, index=[hebdo.index[-1] + pd.Timedelta(days=7 * h) for h in range(1, HORIZON + 1)],
                         name="prevision_tnd")
    fac = factures if bundle["avec_factures"] else None
    D = _lignes_entreprise(hebdo, echelle, _code_secteur(secteur, bundle["secteurs"]), fac, False)
    pred = np.clip(bundle["modele"].predict(D[bundle["variables"]]), 0, None) * echelle
    return pd.Series(pred, index=D["cible"].values, name="prevision_tnd")


def resume_30_60_90(prevision):
    """Cumul des prévisions à ≈ 30, 60 et 90 jours (4, 9 et 13 semaines)."""
    cumul = prevision.cumsum()
    return {"30j": float(cumul.iloc[3]), "60j": float(cumul.iloc[8]), "90j": float(cumul.iloc[12])}


def prevoir_tresorerie(m_entrees, m_sorties, transactions, solde_actuel,
                       fac_clients=None, fac_fournisseurs=None, secteur=None):
    """Entrées, sorties, flux net et solde prévus semaine par semaine (F-07)."""
    e = prevoir(m_entrees, transactions, fac_clients, secteur)
    s = prevoir(m_sorties, transactions, fac_fournisseurs, secteur)
    df = pd.DataFrame({"entrees": e, "sorties": s})
    df["flux_net"] = df["entrees"] - df["sorties"]
    df["solde_prevu"] = solde_actuel + df["flux_net"].cumsum()
    return df


def sauver(bundle, chemin):
    Path(chemin).parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(bundle, chemin)


def charger(chemin):
    return joblib.load(chemin)


# ---------------------------------------------------------------- évaluation (dev)
def _wape(reel, pred):
    return (reel - pred).abs().sum() / reel.abs().sum()


def evaluer(transactions, factures, secteurs, cible, n_test=HORIZON):
    """Entraîne sur le passé, prévoit les n_test dernières semaines, compare à la baseline. Renvoie un tableau par entreprise."""
    fin = pd.to_datetime(transactions["date_operation"]).max()
    fin = fin - pd.Timedelta(days=(fin.weekday() - 5) % 7)       # dernier samedi
    coupure = fin - pd.Timedelta(days=7 * n_test)
    avant = transactions[pd.to_datetime(transactions["date_operation"]) <= coupure]
    bundle = entrainer(avant, cible, factures, secteurs)
    lignes = []
    for t, tx in transactions.groupby("tenant_id"):
        reel = serie_hebdo(tx, cible)
        reel = reel[reel.index > coupure].iloc[:n_test]
        passe = avant[avant["tenant_id"] == t]
        fac = factures[factures["tenant_id"] == t] if factures is not None else None
        pred = prevoir(bundle, passe, fac, secteurs.get(t)).iloc[:len(reel)]
        base = pd.Series(serie_hebdo(passe, cible).tail(8).mean(), index=reel.index)
        lignes.append(dict(tenant_id=t,
                           wape_baseline=_wape(reel, base), wape_modele=_wape(reel, pd.Series(pred.values, index=reel.index)),
                           total_baseline=abs(base.sum() - reel.sum()) / reel.sum(),
                           total_modele=abs(pred.sum() - reel.sum()) / reel.sum()))
    return pd.DataFrame(lignes).set_index("tenant_id")


if __name__ == "__main__":
    import warnings
    warnings.filterwarnings("ignore")
    racine = Path(__file__).resolve().parents[2]
    xl = pd.ExcelFile(racine / "data" / "raw" / "dataset_plateforme_financiere_tunisie.xlsx")
    tx = xl.parse("transactions")
    ent = xl.parse("entreprises")
    fact = xl.parse("factures")
    secteurs = dict(zip(ent["tenant_id"], ent["secteur_activite"]))
    fac = {"entrees": fact[fact["type_facture"] == "Client"], "sorties": fact[fact["type_facture"] == "Fournisseur"]}

    for cible in ["entrees", "sorties"]:
        r = evaluer(tx, fac[cible], secteurs, cible)
        print(f"\n=== {cible} : médiane sur {len(r)} entreprises (13 dernières semaines) ===")
        print(r.median().round(3).to_string())
        sauver(entrainer(tx, cible, fac[cible], secteurs), racine / "ml" / "forecasting" / "modeles" / f"prevision_{cible}.joblib")
    print("\nModèles sauvegardés dans ml/forecasting/modeles/")