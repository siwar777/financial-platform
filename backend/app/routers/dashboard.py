from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import CurrentUser, get_tenant_user

router = APIRouter(prefix="/dashboard", tags=["dashboard"])


def build_filter(user: CurrentUser, date_from: date | None, date_to: date | None):
    """WHERE clause + params. tenant_id comes ONLY from the token."""
    if date_from and date_to and date_from > date_to:
        raise HTTPException(status_code=400, detail="date_from must be before date_to")
    where = ["tenant_id = :tenant_id"]
    params: dict = {"tenant_id": user.tenant_id}
    if date_from:
        where.append("date_operation >= :date_from")
        params["date_from"] = date_from
    if date_to:
        where.append("date_operation <= :date_to")
        params["date_to"] = date_to
    return " AND ".join(where), params


@router.get("/summary")
def summary(
    date_from: date | None = None,
    date_to: date | None = None,
    user: CurrentUser = Depends(get_tenant_user),
    db: Session = Depends(get_db),
):
    where_sql, params = build_filter(user, date_from, date_to)

    totals = db.execute(
        text(
            "SELECT "
            "COALESCE(SUM(montant_tnd) FILTER (WHERE montant_tnd > 0), 0) AS revenue, "
            "COALESCE(-SUM(montant_tnd) FILTER (WHERE montant_tnd < 0), 0) AS expenses, "
            "COUNT(*) AS transactions "
            f"FROM core.transactions WHERE {where_sql}"
        ),
        params,
    ).mappings().one()

    # Current balance of each account = balance after its last transaction
    # (falls back to the initial balance for an account without transactions)
    accounts = db.execute(
        text(
            "WITH last_tx AS ("
            "  SELECT DISTINCT ON (compte_id) compte_id, solde_apres_operation_tnd AS solde "
            "  FROM core.transactions WHERE tenant_id = :tenant_id "
            "  ORDER BY compte_id, date_operation DESC, heure_operation DESC, transaction_id DESC"
            ") "
            "SELECT c.compte_id, c.intitule, c.banque, "
            "       COALESCE(l.solde, c.solde_initial) AS solde "
            "FROM core.comptes_bancaires c "
            "LEFT JOIN last_tx l ON l.compte_id = c.compte_id "
            "WHERE c.tenant_id = :tenant_id ORDER BY c.compte_id"
        ),
        {"tenant_id": user.tenant_id},
    ).mappings().all()

    revenue = float(totals["revenue"])
    expenses = float(totals["expenses"])
    return {
        "balance": round(sum(float(a["solde"]) for a in accounts), 3),
        "revenue": round(revenue, 3),
        "expenses": round(expenses, 3),
        "net_flow": round(revenue - expenses, 3),
        "transactions": totals["transactions"],
        "accounts": [
            {
                "compte_id": a["compte_id"],
                "intitule": a["intitule"],
                "banque": a["banque"],
                "solde": float(a["solde"]),
            }
            for a in accounts
        ],
    }


@router.get("/monthly")
def monthly(
    date_from: date | None = None,
    date_to: date | None = None,
    user: CurrentUser = Depends(get_tenant_user),
    db: Session = Depends(get_db),
):
    where_sql, params = build_filter(user, date_from, date_to)
    rows = db.execute(
        text(
            "SELECT to_char(date_trunc('month', date_operation), 'YYYY-MM') AS month, "
            "COALESCE(SUM(montant_tnd) FILTER (WHERE montant_tnd > 0), 0) AS revenue, "
            "COALESCE(-SUM(montant_tnd) FILTER (WHERE montant_tnd < 0), 0) AS expenses "
            f"FROM core.transactions WHERE {where_sql} "
            "GROUP BY 1 ORDER BY 1"
        ),
        params,
    ).mappings().all()
    return [
        {
            "month": r["month"],
            "revenue": round(float(r["revenue"]), 3),
            "expenses": round(float(r["expenses"]), 3),
            "net_flow": round(float(r["revenue"]) - float(r["expenses"]), 3),
        }
        for r in rows
    ]


@router.get("/by-category")
def by_category(
    type: str = Query("debit", pattern="^(debit|credit)$"),
    date_from: date | None = None,
    date_to: date | None = None,
    user: CurrentUser = Depends(get_tenant_user),
    db: Session = Depends(get_db),
):
    where_sql, params = build_filter(user, date_from, date_to)
    sign = "montant_tnd < 0" if type == "debit" else "montant_tnd > 0"
    rows = db.execute(
        text(
            "SELECT COALESCE(categorie, 'Non classé') AS categorie, "
            "SUM(abs(montant_tnd)) AS total, COUNT(*) AS transactions "
            f"FROM core.transactions WHERE {where_sql} AND {sign} "
            "GROUP BY 1 ORDER BY total DESC"
        ),
        params,
    ).mappings().all()
    grand_total = sum(float(r["total"]) for r in rows)
    return {
        "type": type,
        "total": round(grand_total, 3),
        "categories": [
            {
                "categorie": r["categorie"],
                "total": round(float(r["total"]), 3),
                "transactions": r["transactions"],
                "percent": round(100 * float(r["total"]) / grand_total, 1) if grand_total else 0,
            }
            for r in rows
        ],
    }