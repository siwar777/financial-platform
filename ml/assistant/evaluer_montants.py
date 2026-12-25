"""Compare les montants de l'assistant avec un calcul SQL independant.
Depuis le dossier financial-platform :  python ml/assistant/evaluer_montants.py"""
import os, sys
from datetime import date, timedelta
from pathlib import Path

backend = Path(__file__).resolve().parents[2] / "backend"
sys.path.insert(0, str(backend)); os.chdir(backend)
from sqlalchemy import text  # noqa: E402
from app.assistant.queries import run  # noqa: E402
from app.core.database import SessionLocal  # noqa: E402

ok = total = 0
with SessionLocal() as db:
    for t in db.execute(text("SELECT DISTINCT tenant_id FROM core.transactions ORDER BY 1")).scalars().all():
        rows = db.execute(text("SELECT date_operation, montant_tnd FROM core.transactions WHERE tenant_id = :t AND date_operation <= CURRENT_DATE"), {"t": t}).all()
        last = max(r[0] for r in rows)
        month, prev_end = last.replace(day=1), last.replace(day=1) - timedelta(days=1)
        for period, start, end in [("this_month", month, last), ("last_month", prev_end.replace(day=1), prev_end),
                                   ("this_year", date(last.year, 1, 1), last)]:
            for intent, sign in [("expenses", -1), ("revenue", 1)]:
                expected = sum(m * sign for d, m in rows if start <= d <= end and m * sign > 0)
                answer, _ = run(db, t, intent, period, True)
                total += 1
                if f"{float(expected):,.3f}".replace(",", " ") in answer:
                    ok += 1
                else:
                    print(f"FAUX entreprise {t} {intent} {period} : attendu {expected}, reponse : {answer}")
print(f"{ok}/{total} montants exacts = {ok / total:.0%}")
