from typing import Literal

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import CurrentUser, get_tenant_user
from app.services.anomalies import detect

router = APIRouter(prefix="/anomalies", tags=["anomalies"])

LEVELS = ("Élevée", "Moyenne", "Faible")


@router.get("")
def list_anomalies(
    gravite: Literal["Élevée", "Moyenne", "Faible"] | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    user: CurrentUser = Depends(get_tenant_user),
    db: Session = Depends(get_db),
):
    # tenant_id comes ONLY from the token
    found = detect(db, user.tenant_id)
    rows = [] if found is None else found.sort_values(
        ["date_operation", "transaction_id"], ascending=False).to_dict("records")
    counts = {level: sum(r["gravite"] == level for r in rows) for level in LEVELS}
    if gravite:
        rows = [r for r in rows if r["gravite"] == gravite]
    start = (page - 1) * page_size
    return {
        "items": [{**r, "transaction_id": int(r["transaction_id"]),
                   "date_operation": r["date_operation"].date()}
                  for r in rows[start:start + page_size]],
        "counts": counts,
        "total": len(rows),
        "page": page,
        "pages": (len(rows) + page_size - 1) // page_size,
    }
