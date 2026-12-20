from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, EmailStr, Field, field_validator
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core import roles
from app.core.database import get_db
from app.core.deps import CurrentUser, get_company_admin
from app.core.security import check_password_strength, hash_password
from app.core.audit import log_event

router = APIRouter(prefix="/users", tags=["users"])

USER_COLS = (
    "user_id, prenom, nom, email, telephone, role, statut, "
    "date_creation, derniere_connexion"
)

# A company admin can never create a platform admin
TenantRole = Literal["Administrateur d'entreprise", "Responsable financier", "Comptable"]


class UserCreate(BaseModel):
    prenom: str = Field(min_length=1, max_length=100)
    nom: str = Field(min_length=1, max_length=100)
    email: EmailStr
    telephone: str | None = Field(None, max_length=30)
    role: TenantRole
    password: str

    @field_validator("password")
    @classmethod
    def strong_password(cls, v: str) -> str:
        return check_password_strength(v)


class UserUpdate(BaseModel):
    prenom: str | None = Field(None, min_length=1, max_length=100)
    nom: str | None = Field(None, min_length=1, max_length=100)
    telephone: str | None = Field(None, max_length=30)
    role: TenantRole | None = None
    statut: Literal["Actif", "Inactif"] | None = None
    password: str | None = None

    @field_validator("password")
    @classmethod
    def strong_password(cls, v: str | None) -> str | None:
        return None if v is None else check_password_strength(v)


@router.get("")
def list_users(
    user: CurrentUser = Depends(get_company_admin),
    db: Session = Depends(get_db),
):
    rows = db.execute(
        text(f"SELECT {USER_COLS} FROM core.utilisateurs WHERE tenant_id = :t ORDER BY user_id"),
        {"t": user.tenant_id},
    ).mappings().all()
    return [dict(r) for r in rows]


@router.post("", status_code=201)
def create_user(
    body: UserCreate,
    request: Request,
    user: CurrentUser = Depends(get_company_admin),
    db: Session = Depends(get_db),
):
    if db.execute(
        text("SELECT 1 FROM core.utilisateurs WHERE lower(email) = lower(:e)"),
        {"e": body.email},
    ).first():
        raise HTTPException(status_code=409, detail="This email is already registered")

    try:
        created = dict(
            db.execute(
                text(
                    "INSERT INTO core.utilisateurs "
                    "(tenant_id, prenom, nom, email, telephone, role, statut, "
                    " date_creation, mot_de_passe_hash) "
                    "VALUES (:t, :prenom, :nom, :email, :tel, :role, 'Actif', "
                    "        CURRENT_DATE, :h) "
                    f"RETURNING {USER_COLS}"
                ),
                {
                    "t": user.tenant_id,  # from the token, never from the body
                    "prenom": body.prenom,
                    "nom": body.nom,
                    "email": body.email,
                    "tel": body.telephone,
                    "role": body.role,
                    "h": hash_password(body.password),
                },
            ).mappings().one()
        )
        log_event(db, "user_created", request=request, tenant_id=user.tenant_id,
                  user_id=user.user_id,
                  details={"target_email": body.email, "role": body.role})
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="This email is already registered")
    return created


@router.patch("/{user_id}")
def update_user(
    user_id: int,
    body: UserUpdate,
    request: Request,
    user: CurrentUser = Depends(get_company_admin),
    db: Session = Depends(get_db),
):
    # The target must belong to the admin's company, otherwise it "does not exist"
    target = db.execute(
        text("SELECT user_id, role, statut FROM core.utilisateurs "
             "WHERE user_id = :id AND tenant_id = :t"),
        {"id": user_id, "t": user.tenant_id},
    ).mappings().first()
    if not target:
        raise HTTPException(status_code=404, detail="User not found")

    data = {k: v for k, v in body.model_dump(exclude_unset=True).items() if v is not None}
    if not data:
        raise HTTPException(status_code=400, detail="Nothing to update")

    # A company must always keep at least one active administrator
    new_role = data.get("role", target["role"])
    new_statut = data.get("statut", target["statut"])
    was_active_admin = target["role"] == roles.COMPANY_ADMIN and target["statut"] == "Actif"
    still_active_admin = new_role == roles.COMPANY_ADMIN and new_statut == "Actif"
    if was_active_admin and not still_active_admin:
        others = db.execute(
            text("SELECT COUNT(*) FROM core.utilisateurs "
                 "WHERE tenant_id = :t AND role = :r AND statut = 'Actif' AND user_id <> :id"),
            {"t": user.tenant_id, "r": roles.COMPANY_ADMIN, "id": user_id},
        ).scalar()
        if others == 0:
            raise HTTPException(
                status_code=400,
                detail="A company must keep at least one active administrator",
            )

    sets: list[str] = []
    params: dict = {"id": user_id, "t": user.tenant_id}
    for field in ("prenom", "nom", "telephone", "role", "statut"):  # fixed whitelist
        if field in data:
            sets.append(f"{field} = :{field}")
            params[field] = data[field]
    if "password" in data:
        sets.append("mot_de_passe_hash = :h")
        params["h"] = hash_password(data["password"])

    updated = dict(
        db.execute(
            text(
                f"UPDATE core.utilisateurs SET {', '.join(sets)} "
                f"WHERE user_id = :id AND tenant_id = :t RETURNING {USER_COLS}"
            ),
            params,
        ).mappings().one()
    )
    log_event(db, "user_updated", request=request, tenant_id=user.tenant_id,
              user_id=user.user_id,
              details={"target_user_id": user_id, "changed": sorted(data)})
    db.commit()
    return updated