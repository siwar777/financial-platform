import re

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, Field
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.assistant.intents import classify, normalize
from app.assistant.queries import run
from app.assistant.rag import explain
from app.core.audit import log_event
from app.core.database import SessionLocal, get_db
from app.core.deps import CurrentUser, get_account_manager
from app.core.rate_limit import rate_limit

router = APIRouter(prefix="/assistant", tags=["assistant"])


class Question(BaseModel):
    question: str = Field(min_length=3, max_length=500)


@router.post("/ask", dependencies=[Depends(rate_limit("assistant", 20, 60))])
def ask(
    body: Question,
    request: Request,
    user: CurrentUser = Depends(get_account_manager),  # company admin + finance manager
    db: Session = Depends(get_db),
):
    english = r"\b(what|how|is|are|our|the|show|which|do|we|my)\b"
    fr = not re.search(english, normalize(body.question))
    query = classify(body.question)

    if query.intent in ("greeting", "help"):
        answer = ("Bonjour ! Je peux vous donner le solde, les dépenses, les recettes, un résumé du mois, "
                  "les anomalies et la prévision à 30, 60 et 90 jours." if fr
                  else "Hello! I can give you the balance, expenses, revenue, a monthly summary, "
                       "anomalies and the 30, 60 and 90 day forecast.")
        source = None
    elif query.intent == "off_topic":
        answer = ("Je réponds uniquement aux questions sur les finances de votre entreprise." if fr
                  else "I only answer questions about your company's finances.")
        source = None
    else:
        with SessionLocal() as ro:  # separate session so the database enforces read-only
            ro.execute(text("SET TRANSACTION READ ONLY"))
            ro.execute(text("SET LOCAL statement_timeout = '5s'"))
            if query.intent == "explain":
                answer, source = explain(ro, user.tenant_id, body.question, fr)
            else:
                answer, source = run(ro, user.tenant_id, query.intent, query.period, fr, body.question)

    log_event(db, "assistant_question", request=request, tenant_id=user.tenant_id,
              user_id=user.user_id,
              details={"question": body.question, "intent": query.intent})
    db.commit()
    return {"answer": answer, "intent": query.intent, "source": source}
