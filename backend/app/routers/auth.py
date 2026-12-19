from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import CurrentUser, get_current_user
from app.core.security import create_access_token, verify_password

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/login")
def login(form: OAuth2PasswordRequestForm = Depends(), db: Session = Depends(get_db)):
    # In the form, "username" is the user's email
    user = db.execute(
        text(
            "SELECT user_id, tenant_id, role, statut, mot_de_passe_hash "
            "FROM core.utilisateurs WHERE lower(email) = lower(:email)"
        ),
        {"email": form.username},
    ).mappings().first()

    if (
        not user
        or user["statut"] != "Actif"
        or not verify_password(form.password, user["mot_de_passe_hash"])
    ):
        # same message in every case, so nobody can learn which emails exist
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )

    db.execute(
        text("UPDATE core.utilisateurs SET derniere_connexion = now() WHERE user_id = :id"),
        {"id": user["user_id"]},
    )
    db.commit()

    token = create_access_token(user["user_id"], user["tenant_id"], user["role"])
    return {"access_token": token, "token_type": "bearer"}


@router.get("/me")
def me(user: CurrentUser = Depends(get_current_user)):
    return user