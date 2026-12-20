from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.security import OAuth2PasswordRequestForm
from pydantic import BaseModel, EmailStr, Field, field_validator
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from app.core.rate_limit import rate_limit

from app.core import roles
from app.core.audit import log_event
from app.core.database import get_db
from app.core.deps import CurrentUser, get_current_user
from app.core.security import (
    check_password_strength,
    create_access_token,
    hash_password,
    verify_password,
)

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/login", dependencies=[Depends(rate_limit("login", 10, 60))])
def login(
    request: Request,
    form: OAuth2PasswordRequestForm = Depends(),
    db: Session = Depends(get_db),
):
    # In the form, "username" is the user's email
    user = db.execute(
        text(
            "SELECT u.user_id, u.tenant_id, u.role, u.statut, u.mot_de_passe_hash, "
            "       e.statut AS company_statut "
            "FROM core.utilisateurs u "
            "LEFT JOIN core.entreprises e ON e.tenant_id = u.tenant_id "
            "WHERE lower(u.email) = lower(:email)"
        ),
        {"email": form.username},
    ).mappings().first()

    if (
        not user
        or user["statut"] != "Actif"
        or not verify_password(form.password, user["mot_de_passe_hash"])
    ):
        log_event(
            db, "login_failed", request=request,
            tenant_id=user["tenant_id"] if user else None,
            user_id=user["user_id"] if user else None,
            details={"email": form.username[:200]},
        )
        db.commit()
        # same message in every case, so nobody can learn which emails exist
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )

    # Checked only after the password is correct, so it reveals nothing to strangers
    if user["tenant_id"] is not None and user["company_statut"] != "Active":
        log_event(
            db, "login_blocked", request=request,
            tenant_id=user["tenant_id"], user_id=user["user_id"],
            details={"reason": "company suspended"},
        )
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Your company account is suspended",
        )

    db.execute(
        text("UPDATE core.utilisateurs SET derniere_connexion = now() WHERE user_id = :id"),
        {"id": user["user_id"]},
    )
    log_event(
        db, "login_success", request=request,
        tenant_id=user["tenant_id"], user_id=user["user_id"],
    )
    db.commit()

    token = create_access_token(user["user_id"], user["tenant_id"], user["role"])
    return {"access_token": token, "token_type": "bearer"}


@router.get("/me")
def me(user: CurrentUser = Depends(get_current_user)):
    return user


class CompanyRegistration(BaseModel):
    raison_sociale: str = Field(min_length=2, max_length=200)
    matricule_fiscal: str = Field(min_length=5, max_length=50)
    secteur_activite: str | None = Field(None, max_length=100)
    ville: str | None = Field(None, max_length=100)
    admin_prenom: str = Field(min_length=1, max_length=100)
    admin_nom: str = Field(min_length=1, max_length=100)
    admin_email: EmailStr
    admin_password: str

    @field_validator("admin_password")
    @classmethod
    def strong_password(cls, v: str) -> str:
        return check_password_strength(v)


@router.post("/register-company", status_code=status.HTTP_201_CREATED,
             dependencies=[Depends(rate_limit("register", 5, 3600))])
def register_company(
    body: CompanyRegistration,
    request: Request,
    db: Session = Depends(get_db),
):
    """Public: creates a company and its first administrator."""
    if db.execute(
        text("SELECT 1 FROM core.utilisateurs WHERE lower(email) = lower(:e)"),
        {"e": body.admin_email},
    ).first():
        raise HTTPException(status_code=409, detail="This email is already registered")
    if db.execute(
        text("SELECT 1 FROM core.entreprises WHERE matricule_fiscal = :m"),
        {"m": body.matricule_fiscal},
    ).first():
        raise HTTPException(status_code=409, detail="This company is already registered")

    try:
        tenant_id = db.execute(
            text(
                "INSERT INTO core.entreprises "
                "(raison_sociale, matricule_fiscal, secteur_activite, ville, devise, "
                " date_inscription_plateforme, statut) "
                "VALUES (:rs, :mf, :sect, :ville, 'TND', CURRENT_DATE, 'Active') "
                "RETURNING tenant_id"
            ),
            {
                "rs": body.raison_sociale,
                "mf": body.matricule_fiscal,
                "sect": body.secteur_activite,
                "ville": body.ville,
            },
        ).scalar_one()
        user_id = db.execute(
            text(
                "INSERT INTO core.utilisateurs "
                "(tenant_id, prenom, nom, email, role, statut, date_creation, mot_de_passe_hash) "
                "VALUES (:t, :prenom, :nom, :email, :role, 'Actif', CURRENT_DATE, :h) "
                "RETURNING user_id"
            ),
            {
                "t": tenant_id,
                "prenom": body.admin_prenom,
                "nom": body.admin_nom,
                "email": body.admin_email,
                "role": roles.COMPANY_ADMIN,
                "h": hash_password(body.admin_password),
            },
        ).scalar_one()
        log_event(
            db, "company_registered", request=request,
            tenant_id=tenant_id, user_id=user_id,
            details={"raison_sociale": body.raison_sociale},
        )
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="This company or email is already registered")

    return {"tenant_id": tenant_id, "user_id": user_id}