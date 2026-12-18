import os
import joblib
import pandas as pd

_CHEMIN = os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "models", "classification_depenses.joblib"
)
_modele = None


def _charger():
    global _modele
    if _modele is None:
        _modele = joblib.load(_CHEMIN)
    return _modele


def classer_depenses(tx):
    """Transactions -> catégorie prédite pour chaque transaction."""
    texte = tx["sens"].astype(str) + " " + tx["libelle"].astype(str)
    categories = _charger().predict(texte)
    return pd.DataFrame({
        "transaction_id": tx["transaction_id"].values,
        "categorie": categories,
    })
