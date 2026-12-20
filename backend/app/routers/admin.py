from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core import roles
from app.core.database import get_db
from app.core.deps import CurrentUser, require_role
from app.core.audit import log_event

router = APIRouter(prefix="/admin", tags=["platform admin"])

platform_admin = require_role(roles.PLATFORM_ADMIN)


class CompanyStatus(BaseModel):
    statut: Literal["Active", "Suspended"]


@router.get("/companies")
def list_companies(
    user: CurrentUser = Depends(platform_admin),
    db: Session = Depends(get_db),
):
    rows = db.execute(
        text(
            "SELECT e.tenant_id, e.raison_sociale, e.secteur_activite, e.ville, "
            "       e.statut, e.date_inscription_plateforme, "
            "       (SELECT COUNT(*) FROM core.utilisateurs u "
            "        WHERE u.tenant_id = e.tenant_id) AS users "
            "FROM core.entreprises e ORDER BY e.tenant_id"
        )
    ).mappings().all()
    return [dict(r) for r in rows]


@router.patch("/companies/{tenant_id}/status")
def set_company_status(
    tenant_id: int,
    body: CompanyStatus,
    request: Request,
    user: CurrentUser = Depends(platform_admin),
    db: Session = Depends(get_db),
):
    row = db.execute(
        text(
            "UPDATE core.entreprises SET statut = :s WHERE tenant_id = :t "
            "RETURNING tenant_id, raison_sociale, statut"
        ),
        {"s": body.statut, "t": tenant_id},
    ).mappings().first()
    if not row:
        db.rollback()
        raise HTTPException(status_code=404, detail="Company not found")
    result = dict(row)
    log_event(db, "company_status_changed", request=request, tenant_id=tenant_id,
              user_id=user.user_id, details={"statut": body.statut})
    db.commit()
    return result