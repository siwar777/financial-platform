"""Fixed, parameterised, read-only queries. Every one filters on tenant_id (from the token).
The answer text is built here, so amounts always come from the database."""
import re
from datetime import date, timedelta

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.assistant.intents import normalize
from app.services.anomalies import detect
from app.services.forecast import forecast

MONTHS = ["janvier", "fevrier", "mars", "avril", "mai", "juin", "juillet", "aout",
          "septembre", "octobre", "novembre", "decembre"]
# "may" is left out: it is also an ordinary English word
ENGLISH_MONTHS = ["january", "february", "march", "april", None, "june", "july", "august",
                  "september", "october", "november", "december"]


def named_month(question: str, last: date) -> tuple[date, date] | None:
    """"en septembre", "March 2025" -> bounds of that month (latest one if no year)."""
    words = normalize(question)
    for number, names in enumerate(zip(MONTHS, ENGLISH_MONTHS), start=1):
        if any(n and re.search(rf"\b{n}\b", words) for n in names):
            year = re.search(r"\b20\d\d\b", words)
            year = int(year.group()) if year else last.year - (number > last.month)
            following = date(year + number // 12, number % 12 + 1, 1)
            return date(year, number, 1), following - timedelta(days=1)
    return None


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
    start, end = named_month(question, last) or period_bounds(period, last)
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

        found = detect(db, tenant_id)
        if found is None:
            found = pd.DataFrame(columns=["date_operation", "libelle", "montant_tnd", "raison", "gravite"])
        found = found[(found.date_operation >= pd.Timestamp(start)) & (found.date_operation <= pd.Timestamp(end))]
        head = f"{len(found)} opération(s) à vérifier {span}" if fr else f"{len(found)} transaction(s) to check {span}"
        lines = "".join(
            f"\n- {r.date_operation:%Y-%m-%d} | {r.libelle} | {money(r.montant_tnd)} | {r.raison} ({r.gravite})"
            for r in found.sort_values("date_operation", ascending=False).head(5).itertuples())
        return f"{head}.{lines}", "core.transactions + ml/anomaly_detection"

    if intent == "forecast":
        result = forecast(db, tenant_id)
        if result is None:
            return ("Il faut au moins 8 semaines d'opérations pour une prévision." if fr
                    else "At least 8 weeks of transactions are needed for a forecast."), None
        lines = "".join(
            (f"\n- à {h['days']} jours ({h['date']}) : {money(h['balance'])} "
             f"(entre {money(h['low'])} et {money(h['high'])})") if fr else
            (f"\n- in {h['days']} days ({h['date']}): {money(h['balance'])} "
             f"(between {money(h['low'])} and {money(h['high'])})")
            for h in result["horizons"])
        head = (f"Solde au {result['as_of']} : {money(result['balance'])}. Solde estimé :" if fr
                else f"Balance as of {result['as_of']}: {money(result['balance'])}. Estimated balance:")
        note = ("Estimation à partir des 8 dernières semaines." if fr
                else "Estimate based on the last 8 weeks.")
        return f"{head}{lines}\n{note}", "core.transactions (prévision)"

    raise ValueError(f"unknown intent: {intent}")


def summary(db: Session, tenant_id: int, question: str, fr: bool) -> tuple[str, str] | None:
    """Readable overview of one month, compared with the month before. Amounts come from SQL."""
    t = {"t": tenant_id}
    last = db.execute(text("SELECT MAX(date_operation) FROM core.transactions "
                           "WHERE tenant_id = :t AND date_operation <= CURRENT_DATE"), t).scalar()
    if last is None:
        return None
    last_month = re.search(r"mois dernier|mois passe|last month", normalize(question))
    start, end = named_month(question, last) or period_bounds(
        "last_month" if last_month else "this_month", last)
    previous = (start - timedelta(days=1)).replace(day=1)
    rows = db.execute(text(
        "SELECT date_operation >= :start AS current, COALESCE(categorie, 'Non classé') AS name, "
        "COALESCE(SUM(montant_tnd) FILTER (WHERE montant_tnd > 0), 0) AS income, "
        "COALESCE(-SUM(montant_tnd) FILTER (WHERE montant_tnd < 0), 0) AS spent "
        "FROM core.transactions WHERE tenant_id = :t AND date_operation BETWEEN :previous AND :end "
        "GROUP BY 1, 2"), {**t, "start": start, "previous": previous, "end": end}).all()
    now = [r for r in rows if r.current]
    before = {r.name: r.spent for r in rows if not r.current}
    month = f"{start:%Y-%m}"
    if not now:
        return ((f"Aucune opération en {month}." if fr else f"No transactions in {month}."),
                f"documents : {month}")

    income, spent = sum(r.income for r in now), sum(r.spent for r in now)
    old_income = sum(r.income for r in rows if not r.current)
    old_spent = sum(before.values())

    def change(new, old):
        if not old:
            return ""
        pct = f"{(float(new) / float(old) - 1) * 100:+.0f} %"
        return f" ({pct} par rapport à {previous:%Y-%m})" if fr else f" ({pct} vs {previous:%Y-%m})"

    net = income - spent
    top = [r for r in sorted(now, key=lambda r: r.spent, reverse=True)[:3] if r.spent]
    out = [f"Situation {month}" if fr else f"Overview {month}",
           f"- {'Recettes' if fr else 'Revenue'} : {money(income)}{change(income, old_income)}",
           f"- {'Dépenses' if fr else 'Expenses'} : {money(spent)}{change(spent, old_spent)}",
           f"- {'Flux net' if fr else 'Net flow'} : {money(net)}",
           "", "Principales dépenses :" if fr else "Main expenses:"]
    out += [f"- {r.name} : {money(r.spent)}" for r in top]

    watch = []
    if net < 0:
        watch.append("Les dépenses dépassent les recettes." if fr else "Expenses exceed revenue.")
    rises = sorted(((r.spent - before.get(r.name, 0), r.name) for r in now), reverse=True)[:2]
    if before:
        watch += [f"{'En hausse' if fr else 'Up'} : {name} (+{money(diff)})" for diff, name in rises if diff > 0]
    found = detect(db, tenant_id)
    if found is not None:
        flagged = found[found.date_operation.dt.strftime("%Y-%m") == month]
        if len(flagged):
            watch.append(f"{len(flagged)} opération(s) à vérifier (voir la page Anomalies)." if fr
                         else f"{len(flagged)} transaction(s) to check (see the Anomalies page).")
    if watch:
        out += ["", "À surveiller :" if fr else "To watch:"] + [f"- {w}" for w in watch]
    return "\n".join(out), f"documents : {month}, {previous:%Y-%m}"
