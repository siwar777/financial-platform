import os
import joblib
import numpy as np
import pandas as pd

_CHEMIN = os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "classification_depenses.joblib"
)
_modele = None


def _charger():
    global _modele
    if _modele is None:
        _modele = joblib.load(_CHEMIN)
    return _modele


def classer_depenses(tx):
    """Transactions -> categorie predite pour chaque transaction.

    Colonnes necessaires : libelle et montant_tnd.
    Si 'sens' est absent, il est deduit du signe du montant.
    Si 'transaction_id' est absent, le numero de ligne est utilise.
    """
    if "sens" in tx.columns:
        sens = tx["sens"].astype(str)
    else:
        sens = pd.Series(
            np.where(tx["montant_tnd"] < 0, "D\u00e9bit", "Cr\u00e9dit"), index=tx.index
        )
    texte = sens + " " + tx["libelle"].astype(str)
    categories = _charger().predict(texte)
    ids = tx["transaction_id"].values if "transaction_id" in tx.columns else tx.index.values
    return pd.DataFrame({"transaction_id": ids, "categorie": categories})