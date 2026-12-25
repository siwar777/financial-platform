import os
import sys

_ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.append(os.path.join(_ICI, "classification"))
sys.path.append(os.path.join(_ICI, "anomaly_detection"))

import anomalies
import classification


def analyser_import(tx):
    """Transactions d'UNE entreprise (format de l'import CSV) -> alertes.

    1. classe les depenses si 'categorie' est absente ou incomplete
    2. detecte les anomalies
    Colonnes necessaires : date_operation, libelle, montant_tnd.
    """
    tx = tx.copy().reset_index(drop=True)
    predites = classification.classer_depenses(tx)["categorie"].values
    if "categorie" in tx.columns:
        tx["categorie"] = tx["categorie"].fillna(
            __import__("pandas").Series(predites, index=tx.index)
        )
    else:
        tx["categorie"] = predites
    return anomalies.detecter_anomalies(tx)