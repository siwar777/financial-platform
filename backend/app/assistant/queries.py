"""Fixed, parameterised, read-only queries. Every one filters on tenant_id (from the token).
The answer text is built here, so amounts always come from the database."""
import importlib.util
import re
from datetime import date, timedelta
from pathlib import Path

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.assistant.intents import normalize

ANOMALIES_FILE = Path(__file__).resolve().parents[3] / "ml" / "anomaly_detection" / "anomalies.py"


def money(x) -> str:
    return f"{float(x):,.3f} TND".replace(",", " ")


def category_keys(name: str) -> list[str]:
    """"Loyer et charges locatives" -> full name and "loyer" (generic first words are ignored)."""
    full = normalize(name).rstrip("s")
    first = normalize(name).split()[0].rstrip("s")
    return [full] if first in ("charge", "frai", "autre", "achat", "divers") else [full, first]


def period_bounds(period: str, last: date) -> tuple[date, date]:
    """Periods are relative to the company's LAST transaction (the dataset is historical)."""
    first = last.replace(day=1)
    if period == "last_month":
        end = first - timedelta(days=1)
        return end.replace(day=1), end
    if period == "this_year":
        return date(last.year, 1, 1), last
    if period == "all":
        return date(1900, 1, 1), last
    return first, last


def run(db: Session, tenant_id: int, intent: str, period: str, fr: bool, question: str = "") -> tuple[str, str | None]:
    """Returns (answer, source)."""
    t = {"t": tenant_id}
    last = db.execute(
        # dates in the future are data errors: they must not define "this month"
        text("SELECT MAX(date_operation) FROM core.transactions "
             "WHERE tenant_id = :t AND date_operation <= CURRENT_DATE"), t
    ).scalar()
    if last is None:
        return ("Aucune transaction disponible." if fr else "No transactions available."), None
    last = date.fromisoformat(str(last)[:10])
    start, end = period_bounds(period, last)
    p = {**t, "start": start, "end": end}
    span = f"du {start} au {end}" if fr else f"from {start} to {end}"
    source = "core.transactions" + (f" ({start} → {end})")
    where = "tenant_id = :t AND date_operation BETWEEN :start AND :end"

    if intent in ("expenses", "revenue"):
        sign = "<" if intent == "expenses" else ">"
        # "dépenses en salaires": match the question against THIS company's category names
        categories = db.execute(text(
            "SELECT DISTINCT categorie FROM core.transactions "
            "WHERE tenant_id = :t AND categorie IS NOT NULL"), t).scalars().all()
        words = normalize(question)
        # the data can spell one category in several ways: keep every variant
        matched = [c for c in categories
                   if any(re.search(rf"\b{re.escape(w)}s?\b", words) for w in category_keys(c))]
        # display name: not all caps, longest, capitalised
        category = max(matched, key=lambda c: (not c.isupper(), len(c), c[:1].isupper()), default=None)
        if category:
            category = category[0].upper() + category[1:]
        if matched:
            where += " AND categorie = ANY(:categories)"
            p["categories"] = matched
        total = db.execute(text(
            f"SELECT COALESCE(SUM(abs(montant_tnd)), 0) FROM core.transactions "
            f"WHERE {where} AND montant_tnd {sign} 0"), p).scalar()
        label = {"expenses": ("Total des dépenses", "Total expenses"),
                 "revenue": ("Total des revenus", "Total revenue")}[intent][0 if fr else 1]
        if category:
            label += f" ({category})"
        return f"{label} {span} : {money(total)}.", source

    if intent == "balance":
        total = db.execute(text(
            "SELECT COALESCE(SUM(COALESCE(l.solde, c.solde_initial)), 0) "
            "FROM core.comptes_bancaires c LEFT JOIN ("
            "  SELECT DISTINCT ON (compte_id) compte_id, solde_apres_operation_tnd AS solde "
            "  FROM core.transactions WHERE tenant_id = :t AND date_operation <= CURRENT_DATE "
            "  ORDER BY compte_id, date_operation DESC, transaction_id DESC"
            ") l ON l.compte_id = c.compte_id WHERE c.tenant_id = :t"), t).scalar()
        msg = "Solde total au" if fr else "Total balance as of"
        return f"{msg} {last} : {money(total)}.", "core.comptes_bancaires, core.transactions"

    if intent in ("by_category", "top_expenses"):
        if intent == "by_category":
            sql = (f"SELECT COALESCE(categorie, 'Non classé') AS name, SUM(abs(montant_tnd)) AS total "
                   f"FROM core.transactions WHERE {where} AND montant_tnd < 0 "
                   "GROUP BY 1 ORDER BY total DESC LIMIT 5")
            title = "Dépenses par catégorie" if fr else "Expenses by category"
        else:
            sql = (f"SELECT libelle AS name, abs(montant_tnd) AS total FROM core.transactions "
                   f"WHERE {where} AND montant_tnd < 0 ORDER BY total DESC LIMIT 5")
            title = "Plus grosses dépenses" if fr else "Largest expenses"
        rows = db.execute(text(sql), p).all()
        lines = "".join(f"\n- {r.name} : {money(r.total)}" for r in rows) or " -"
        return f"{title} {span} :{lines}", source

    if intent == "top_increases":
        # last COMPLETE month vs the one before (a partial month would distort the result)
        cur_end = last if (last + timedelta(days=1)).day == 1 else last.replace(day=1) - timedelta(days=1)
        cur = cur_end.replace(day=1)
        prev = (cur - timedelta(days=1)).replace(day=1)
        rows = db.execute(text(
            "SELECT COALESCE(categorie, 'Non classé') AS name, "
            "COALESCE(SUM(abs(montant_tnd)) FILTER (WHERE date_operation >= :cur), 0) - "
            "COALESCE(SUM(abs(montant_tnd)) FILTER (WHERE date_operation < :cur), 0) AS diff "
            "FROM core.transactions WHERE tenant_id = :t AND montant_tnd < 0 "
            "AND date_operation >= :prev AND date_operation <= :end "
            "GROUP BY 1 ORDER BY diff DESC LIMIT 3"),
            {**t, "prev": prev, "cur": cur, "end": cur_end}).all()
        months = f"{cur:%Y-%m} / {prev:%Y-%m}"
        lines = "".join(f"\n- {r.name} : +{money(r.diff)}" for r in rows if r.diff > 0)
        if not lines:
            return (f"Aucune hausse ({months})." if fr else f"No increase ({months})."), source
        title = "Plus fortes hausses" if fr else "Largest increases"
        return f"{title} ({months}) :{lines}", f"core.transactions ({months})"

    if intent == "anomalies":
        import pandas as pd

        spec = importlib.util.spec_from_file_location("anomalies", ANOMALIES_FILE)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)  # Siwar's detector
        rows = db.execute(text(
            "SELECT transaction_id, date_operation, heure_operation, libelle, montant_tnd, categorie "
            "FROM core.transactions WHERE tenant_id = :t"), t).mappings().all()
        tx = pd.DataFrame(rows).fillna({"categorie": "", "libelle": "", "heure_operation": "12:00"})
        tx["montant_tnd"] = tx["montant_tnd"].astype(float)
        found = module.detecter_anomalies(tx)
        found = found[(found.date_operation >= pd.Timestamp(start)) & (found.date_operation <= pd.Timestamp(end))]
        head = f"{len(found)} opération(s) à vérifier {span}" if fr else f"{len(found)} transaction(s) to check {span}"
        lines = "".join(
            f"\n- {r.date_operation:%Y-%m-%d} | {r.libelle} | {money(r.montant_tnd)} | {r.raison} ({r.gravite})"
            for r in found.sort_values("date_operation", ascending=False).head(5).itertuples())
        return f"{head}.{lines}", "core.transactions + ml/anomaly_detection"

    # forecast: the model results are not stored in the database yet
    return ("La prévision de trésorerie n'est pas encore connectée à l'assistant." if fr
            else "The cash-flow forecast is not connected to the assistant yet."), None
