from fastapi import Depends, FastAPI
from sqlalchemy import text
from sqlalchemy.orm import Session
from app.routers import auth
from app.routers import accounts
from app.core.database import get_db
from app.routers import transactions
from app.routers import dashboard
from app.routers import admin, users
from app.routers import imports
from app.routers import audit

app = FastAPI(title="Financial Platform API", version="0.1.0")
app.include_router(auth.router)


@app.get("/health")
def health(db: Session = Depends(get_db)):
    db.execute(text("SELECT 1"))
    return {"status": "ok"}


@app.get("/health/companies")
def count_companies(db: Session = Depends(get_db)):
    n = db.execute(text("SELECT COUNT(*) FROM core.entreprises")).scalar()
    return {"companies": n}

app.include_router(accounts.router)
app.include_router(transactions.router)
app.include_router(dashboard.router)
app.include_router(users.router)
app.include_router(admin.router)
app.include_router(imports.router)
app.include_router(audit.router)