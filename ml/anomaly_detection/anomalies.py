import numpy as np
import pandas as pd

SEUIL_Z = 5
FENETRE_DOUBLON_JOURS = 5
SEUIL_BENEF = 4000
SEUIL_FAIBLE = 3000
SEUIL_ELEVEE = 30000


def detecter_anomalies(tx):
    """Transactions d'UNE entreprise -> opérations suspectes avec raison et gravité."""
    tx = tx.copy().reset_index(drop=True)
    tx["date_operation"] = pd.to_datetime(tx["date_operation"])
    heure = tx["heure_operation"].astype(str).str[:2].astype(int)
    montant_abs = tx["montant_tnd"].abs()

    r_heure = (heure < 7) | (heure >= 22)

    tri = tx.sort_values(["date_operation", "transaction_id"])
    ecart = tri.groupby(["libelle", "montant_tnd"])["date_operation"].diff().dt.days
    r_doublon = (ecart <= FENETRE_DOUBLON_JOURS).reindex(tx.index, fill_value=False)

    r_benef = (
        (tx["categorie"] == "Divers / Non classé")
        & tx["libelle"].str.startswith("VIR EMIS")
        & (montant_abs > SEUIL_BENEF)
    )

    groupe = tx["categorie"] + " | " + tx["libelle"].str.split().str[:2].str.join(" ")
    log_m = np.log1p(montant_abs)
    med = log_m.groupby(groupe).transform("median")
    mad = (log_m - med).abs().groupby(groupe).transform("median")
    z = (log_m - med) / (mad + 0.01)
    r_montant = z > SEUIL_Z

    regles = pd.DataFrame({
        "heure inhabituelle": r_heure,
        "doublon": r_doublon,
        "bénéficiaire inconnu": r_benef,
        "montant aberrant": r_montant,
    })
    alerte = regles.any(axis=1)

    res = tx.loc[alerte, ["transaction_id", "date_operation", "libelle", "montant_tnd"]].copy()
    if res.empty:  # apply() on zero rows would return a DataFrame and crash
        return res.assign(raison=[], gravite=[])
    res["raison"] = regles[alerte].apply(lambda l: ", ".join(l.index[l]), axis=1)
    m = montant_abs[alerte]
    res["gravite"] = np.select(
        [r_benef[alerte], m < SEUIL_FAIBLE, m < SEUIL_ELEVEE],
        ["Élevée", "Faible", "Moyenne"],
        default="Élevée",
    )
    return res.reset_index(drop=True)


def detecter_toutes(tx):
    """Applique detecter_anomalies à chaque entreprise (tenant_id) séparément."""
    return pd.concat(
        [detecter_anomalies(g).assign(tenant_id=t) for t, g in tx.groupby("tenant_id")],
        ignore_index=True,
    )
