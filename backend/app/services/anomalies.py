"""Runs the ML detector (ml/anomaly_detection) on one company's transactions."""
import importlib.util
from functools import lru_cache
from pathlib import Path

from sqlalchemy import text
from sqlalchemy.orm import Session

DETECTOR = Path(__file__).resolve().parents[3] / "ml" / "anomaly_detection" / "anomalies.py"


@lru_cache(maxsize=1)
def _detector():
    spec = importlib.util.spec_from_file_location("anomalies", DETECTOR)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def detect(db: Session, tenant_id: int):
    """DataFrame of suspicious operations, or None if the company has no transaction."""
    import pandas as pd

    rows = db.execute(text(
        "SELECT transaction_id, date_operation, heure_operation, libelle, montant_tnd, categorie "
        "FROM core.transactions WHERE tenant_id = :t"), {"t": tenant_id}).mappings().all()
    if not rows:
        return None
    tx = pd.DataFrame(rows).fillna({"categorie": "", "libelle": "", "heure_operation": "12:00"})
    tx["montant_tnd"] = tx["montant_tnd"].astype(float)
    return _detector().detecter_anomalies(tx)
