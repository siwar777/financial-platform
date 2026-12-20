from datetime import date, timedelta

from fastapi import APIRouter, Depends, Query
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core import roles
from app.core.database import get_db
from app.core.deps import CurrentUser, get_company_admin, require_role

router = APIRouter(tags=["audit"])

platform_admin = require_role(roles.PLATFORM_ADMIN)


def search_audit(db: Session, where: list, params: dict, action, date_from, date_to, page, page_size):
    if action:
        where.append("a.action = :action")
        params["action"] = action
    if date_from:
        where.append("a.created_at >= :date_from")
        params["date_from"] = date_from
    if date_to:
        where.append("a.created_at < :date_to_next")
        params["date_to_next"] = date_to + timedelta(days=1)
    where_sql = " AND ".join(where) if where else "TRUE"

    total = db.execute(
        text(f"SELECT COUNT(*) FROM core.audit_log a WHERE {where_sql}"), params
    ).scalar()
    rows = db.execute(
        text(
            "SELECT a.audit_id, a.created_at, a.tenant_id, a.user_id, u.email AS user_email, "
            "       a.action, a.details, a.ip_address "
            "FROM core.audit_log a LEFT JOIN core.utilisateurs u ON u.user_id = a.user_id "
            f"WHERE {where_sql} "
            "ORDER BY a.created_at DESC, a.audit_id DESC LIMIT :limit OFFSET :offset"
        ),
        {**params, "limit": page_size, "offset": (page - 1) * page_size},
    ).mappings().all()
    return {"items": [dict(r) for r in rows], "total": total, "page": page, "page_size": page_size}


@router.get("/audit")
def company_audit(
    action: str | None = Query(None, max_length=50),
    date_from: date | None = None,
    date_to: date | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    user: CurrentUser = Depends(get_company_admin),
    db: Session = Depends(get_db),
):
    # tenant_id comes ONLY from the token
    return search_audit(
        db, ["a.tenant_id = :tenant_id"], {"tenant_id": user.tenant_id},
        action, date_from, date_to, page, page_size,
    )


@router.get("/admin/audit")
def platform_audit(
    tenant_id: int | None = None,
    action: str | None = Query(None, max_length=50),
    date_from: date | None = None,
    date_to: date | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    user: CurrentUser = Depends(platform_admin),
    db: Session = Depends(get_db),
):
    where, params = [], {}
    if tenant_id is not None:
        where.append("a.tenant_id = :tenant_id")
        params["tenant_id"] = tenant_id
    return search_audit(db, where, params, action, date_from, date_to, page, page_size)