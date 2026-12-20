from datetime import date
from decimal import Decimal

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, Field
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import CurrentUser, get_account_manager, get_tenant_user
from app.core.audit import log_event

router = APIRouter(prefix="/accounts", tags=["accounts"])

ACCOUNT_COLS = (
    "compte_id, intitule, banque, agence, rib, iban, devise, type_compte, "
    "date_ouverture, solde_initial, decouvert_autorise, statut"
)


class AccountCreate(BaseModel):
    intitule: str = Field(min_length=2, max_length=150)
    banque: str = Field(min_length=2, max_length=100)
    agence: str | None = Field(None, max_length=100)
    iban: str | None = Field(None, max_length=40)
    rib: str | None = Field(None, max_length=40)
    date_ouverture: date | None = None
    solde_initial: Decimal = Field(Decimal("0"), ge=-100_000_000, le=100_000_000)
    decouvert_autorise: Decimal = Field(Decimal("0"), ge=0, le=100_000_000)


@router.get("")
def list_accounts(
    user: CurrentUser = Depends(get_tenant_user),
    db: Session = Depends(get_db),
):
    rows = db.execute(
        text(
            f"SELECT {ACCOUNT_COLS} FROM core.comptes_bancaires "
            "WHERE tenant_id = :tenant_id ORDER BY compte_id"
        ),
        {"tenant_id": user.tenant_id},
    ).mappings().all()
    return [dict(r) for r in rows]


@router.post("", status_code=201)
def create_account(
    body: AccountCreate,
    request: Request,
    user: CurrentUser = Depends(get_account_manager),
    db: Session = Depends(get_db),
):
    created = dict(
        db.execute(
            text(
                "INSERT INTO core.comptes_bancaires "
                "(tenant_id, intitule, banque, agence, rib, iban, devise, type_compte, "
                " date_ouverture, solde_initial, decouvert_autorise, statut) "
                "VALUES (:t, :intitule, :banque, :agence, :rib, :iban, 'TND', "
                "        'Compte courant', COALESCE(:d, CURRENT_DATE), :solde, :decouvert, 'Actif') "
                f"RETURNING {ACCOUNT_COLS}"
            ),
            {
                "t": user.tenant_id,  # from the token, never from the body
                "intitule": body.intitule,
                "banque": body.banque,
                "agence": body.agence,
                "rib": body.rib,
                "iban": body.iban,
                "d": body.date_ouverture,
                "solde": body.solde_initial,
                "decouvert": body.decouvert_autorise,
            },
        ).mappings().one()
    )
    log_event(db, "account_created", request=request, tenant_id=user.tenant_id,
              user_id=user.user_id,
              details={"compte_id": created["compte_id"], "intitule": created["intitule"]})
    db.commit()
    return created