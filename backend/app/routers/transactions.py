from datetime import date
from typing import Literal

from fastapi import APIRouter, Depends, Query
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import CurrentUser, get_tenant_user

router = APIRouter(prefix="/transactions", tags=["transactions"])

# Whitelists: column names and directions are NEVER taken from the user as text
SORT_COLUMNS = {"date": "date_operation", "amount": "montant_tnd", "label": "libelle"}

COLUMNS = (
    "transaction_id, compte_id, date_operation, heure_operation, libelle, "
    "montant_tnd, sens, categorie, sous_categorie, mode_paiement, contrepartie, "
    "reference_bancaire, solde_apres_operation_tnd"
)


@router.get("/categories")
def list_categories(
    user: CurrentUser = Depends(get_tenant_user),
    db: Session = Depends(get_db),
):
    """Distinct categories of the user's company (for the frontend filter)."""
    rows = db.execute(
        text(
            "SELECT DISTINCT categorie FROM core.transactions "
            "WHERE tenant_id = :tenant_id AND categorie IS NOT NULL ORDER BY categorie"
        ),
        {"tenant_id": user.tenant_id},
    ).all()
    return [r[0] for r in rows]


@router.get("")
def list_transactions(
    date_from: date | None = None,
    date_to: date | None = None,
    amount_min: float | None = Query(None, ge=0),
    amount_max: float | None = Query(None, ge=0),
    category: str | None = Query(None, max_length=100),
    account_id: int | None = None,
    tx_type: Literal["credit", "debit"] | None = Query(None, alias="type"),
    search: str | None = Query(None, max_length=100),
    sort_by: Literal["date", "amount", "label"] = "date",
    order: Literal["asc", "desc"] = "desc",
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    user: CurrentUser = Depends(get_tenant_user),
    db: Session = Depends(get_db),
):
    # tenant_id comes ONLY from the token
    where = ["tenant_id = :tenant_id"]
    params: dict = {"tenant_id": user.tenant_id}

    if date_from:
        where.append("date_operation >= :date_from")
        params["date_from"] = date_from
    if date_to:
        where.append("date_operation <= :date_to")
        params["date_to"] = date_to
    if amount_min is not None:
        where.append("abs(montant_tnd) >= :amount_min")
        params["amount_min"] = amount_min
    if amount_max is not None:
        where.append("abs(montant_tnd) <= :amount_max")
        params["amount_max"] = amount_max
    if category:
        where.append("categorie = :category")
        params["category"] = category
    if account_id is not None:
        where.append("compte_id = :account_id")
        params["account_id"] = account_id
    if tx_type == "credit":
        where.append("montant_tnd > 0")
    elif tx_type == "debit":
        where.append("montant_tnd < 0")
    if search:
        escaped = search.replace("!", "!!").replace("%", "!%").replace("_", "!_")
        where.append(
            "(libelle ILIKE :search ESCAPE '!' "
            "OR contrepartie ILIKE :search ESCAPE '!' "
            "OR reference_bancaire ILIKE :search ESCAPE '!')"
        )
        params["search"] = f"%{escaped}%"

    where_sql = " AND ".join(where)
    direction = "ASC" if order == "asc" else "DESC"
    sort_col = SORT_COLUMNS[sort_by]

    total = db.execute(
        text(f"SELECT COUNT(*) FROM core.transactions WHERE {where_sql}"), params
    ).scalar()

    rows = db.execute(
        text(
            f"SELECT {COLUMNS} FROM core.transactions WHERE {where_sql} "
            f"ORDER BY {sort_col} {direction}, transaction_id {direction} "
            "LIMIT :limit OFFSET :offset"
        ),
        {**params, "limit": page_size, "offset": (page - 1) * page_size},
    ).mappings().all()

    return {
        "items": [dict(r) for r in rows],
        "total": total,
        "page": page,
        "page_size": page_size,
        "pages": (total + page_size - 1) // page_size,
    }