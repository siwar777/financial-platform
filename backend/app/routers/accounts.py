from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import CurrentUser, get_tenant_user

router = APIRouter(prefix="/accounts", tags=["accounts"])


@router.get("")
def list_accounts(
    user: CurrentUser = Depends(get_tenant_user),
    db: Session = Depends(get_db),
):
    rows = db.execute(
        text(
            "SELECT compte_id, intitule, banque, agence, rib, iban, devise, "
            "type_compte, date_ouverture, solde_initial, decouvert_autorise, statut "
            "FROM core.comptes_bancaires "
            "WHERE tenant_id = :tenant_id "
            "ORDER BY compte_id"
        ),
        {"tenant_id": user.tenant_id},
    ).mappings().all()
    return [dict(r) for r in rows]