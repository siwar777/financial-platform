from dataclasses import dataclass

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core import roles
from app.core.database import get_db
from app.core.security import decode_token

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/auth/login")


@dataclass
class CurrentUser:
    user_id: int
    tenant_id: int | None
    role: str


def get_current_user(token: str = Depends(oauth2_scheme)) -> CurrentUser:
    try:
        payload = decode_token(token)
        return CurrentUser(
            user_id=int(payload["sub"]),
            tenant_id=payload.get("tenant_id"),
            role=payload["role"],
        )
    except (jwt.PyJWTError, KeyError, ValueError):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired token",
            headers={"WWW-Authenticate": "Bearer"},
        )


def require_role(*allowed_roles: str):
    def checker(user: CurrentUser = Depends(get_current_user)) -> CurrentUser:
        if user.role not in allowed_roles:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied")
        return user

    return checker


def _ensure_active_tenant_user(user: CurrentUser, db: Session) -> CurrentUser:
    """A valid token is not enough: the user and the company must still be active."""
    if user.tenant_id is None:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied")
    row = db.execute(
        text(
            "SELECT u.statut AS user_statut, e.statut AS company_statut "
            "FROM core.utilisateurs u "
            "JOIN core.entreprises e ON e.tenant_id = u.tenant_id "
            "WHERE u.user_id = :uid AND u.tenant_id = :tid"
        ),
        {"uid": user.user_id, "tid": user.tenant_id},
    ).mappings().first()
    if not row or row["user_statut"] != "Actif" or row["company_statut"] != "Active":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied")
    return user


def get_tenant_user(
    user: CurrentUser = Depends(
        require_role(roles.COMPANY_ADMIN, roles.FINANCE_MANAGER, roles.ACCOUNTANT)
    ),
    db: Session = Depends(get_db),
) -> CurrentUser:
    return _ensure_active_tenant_user(user, db)


def get_company_admin(
    user: CurrentUser = Depends(require_role(roles.COMPANY_ADMIN)),
    db: Session = Depends(get_db),
) -> CurrentUser:
    return _ensure_active_tenant_user(user, db)
def get_account_manager(
    user: CurrentUser = Depends(require_role(roles.COMPANY_ADMIN, roles.FINANCE_MANAGER)),
    db: Session = Depends(get_db),
) -> CurrentUser:
    return _ensure_active_tenant_user(user, db)