"""F-07: balance forecast at 30, 60 and 90 days for ONE company.

Method: average daily money in and out over the last 8 weeks, projected forward (the
"8-week moving average" baseline of ml/forecasting). The range comes from how much the
weekly net flow varied over the last 26 weeks: it is an indication, not a guarantee.
Internal transfers are left out of the flows: they do not change the company's total."""
from datetime import date, timedelta
from statistics import pstdev

from sqlalchemy import text
from sqlalchemy.orm import Session

WINDOW = 56  # days
HORIZONS = (30, 60, 90)


def forecast(db: Session, tenant_id: int) -> dict | None:
    """None if the company has less than 8 weeks of history."""
    t = {"t": tenant_id}
    first, last = db.execute(text(
        "SELECT MIN(date_operation), MAX(date_operation) FROM core.transactions "
        "WHERE tenant_id = :t AND date_operation <= CURRENT_DATE"), t).one()
    if last is None or (last - first).days + 1 < WINDOW:
        return None

    rows = db.execute(text(
        "SELECT date_operation AS day, "
        "COALESCE(SUM(montant_tnd) FILTER (WHERE montant_tnd > 0), 0) AS money_in, "
        "COALESCE(-SUM(montant_tnd) FILTER (WHERE montant_tnd < 0), 0) AS money_out "
        "FROM core.transactions WHERE tenant_id = :t AND date_operation <= CURRENT_DATE "
        "AND lower(trim(COALESCE(categorie, ''))) <> 'virement interne' "
        "GROUP BY 1"), t).all()
    balance = float(db.execute(text(
        "SELECT COALESCE(SUM(COALESCE(l.solde, c.solde_initial)), 0) "
        "FROM core.comptes_bancaires c LEFT JOIN ("
        "  SELECT DISTINCT ON (compte_id) compte_id, solde_apres_operation_tnd AS solde "
        "  FROM core.transactions WHERE tenant_id = :t AND date_operation <= CURRENT_DATE "
        "  ORDER BY compte_id, date_operation DESC, transaction_id DESC"
        ") l ON l.compte_id = c.compte_id WHERE c.tenant_id = :t"), t).scalar())

    recent = [r for r in rows if r.day > last - timedelta(days=WINDOW)]
    daily_in = sum(float(r.money_in) for r in recent) / WINDOW
    daily_out = sum(float(r.money_out) for r in recent) / WINDOW

    weeks = min(26, ((last - first).days + 1) // 7)
    nets = [0.0] * weeks
    for r in rows:
        age = (last - r.day).days // 7
        if age < weeks:
            nets[age] += float(r.money_in) - float(r.money_out)
    spread = pstdev(nets)

    horizons = []
    for days in HORIZONS:
        expected = balance + (daily_in - daily_out) * days
        margin = spread * (days / 7) ** 0.5
        horizons.append({
            "days": days,
            "date": last + timedelta(days=days),
            "money_in": round(daily_in * days, 3),
            "money_out": round(daily_out * days, 3),
            "balance": round(expected, 3),
            "low": round(expected - margin, 3),
            "high": round(expected + margin, 3),
        })
    return {"as_of": last, "balance": round(balance, 3), "horizons": horizons}
