from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import CurrentUser, get_account_manager
from app.services.forecast import forecast

router = APIRouter(prefix="/forecast", tags=["forecast"])


@router.get("")
def get_forecast(
    user: CurrentUser = Depends(get_account_manager),  # company admin + finance manager
    db: Session = Depends(get_db),
):
    # tenant_id comes ONLY from the token
    result = forecast(db, user.tenant_id)
    return result or {"as_of": None, "balance": None, "horizons": []}
