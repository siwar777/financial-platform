from datetime import time
from decimal import Decimal

from fastapi import APIRouter, Depends, File, HTTPException, Query, Request, Response, UploadFile
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import CurrentUser, get_tenant_user
from app.core.audit import log_event
from app.core.rate_limit import rate_limit
from app.services.csv_import import MAX_BYTES, ImportFormatError, parse_csv

router = APIRouter(prefix="/imports", tags=["imports"])

REPORT_LIMIT = 200  # max rejected rows / warnings returned in one report

TEMPLATE_CSV = (
    "date_operation,heure_operation,libelle,montant_tnd,reference_bancaire,"
    "contrepartie,mode_paiement,categorie\n"
    "2026-11-03,09:15:00,VIREMENT CLIENT EXEMPLE,12500.000,REF-0001,Client Exemple,Virement,\n"
    "2026-11-04,,LOYER NOVEMBRE 2026,-3200.000,REF-0002,Bailleur,Virement,\n"
)

INSERT_SQL = (
    "INSERT INTO core.transactions "
    "(tenant_id, compte_id, date_operation, heure_operation, date_valeur, "
    " reference_bancaire, libelle, montant_tnd, sens, categorie, mode_paiement, "
    " contrepartie, solde_apres_operation_tnd, anomalie_injectee) "
    "VALUES (:t, :c, :date_operation, :heure_operation, :date_valeur, "
    "        :reference_bancaire, :libelle, :montant, :sens, :categorie, :mode_paiement, "
    "        :contrepartie, :solde, false)"
)


@router.get("/template")
def download_template(user: CurrentUser = Depends(get_tenant_user)):
    return Response(
        content=TEMPLATE_CSV,
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="transactions_template.csv"'},
    )


def check_against_database(db: Session, tenant_id: int, account, valid_rows: list) -> Decimal:
    """Adds errors/warnings to rows; returns the balance the import chain starts from."""
    params = {"t": tenant_id, "c": account["compte_id"]}

    last = db.execute(
        text(
            "SELECT date_operation, solde_apres_operation_tnd FROM core.transactions "
            "WHERE tenant_id = :t AND compte_id = :c "
            "ORDER BY date_operation DESC, transaction_id DESC LIMIT 1"
        ),
        params,
    ).mappings().first()
    last_date = last["date_operation"] if last else None
    if last and last["solde_apres_operation_tnd"] is not None:
        start_balance = Decimal(last["solde_apres_operation_tnd"])
    else:
        start_balance = Decimal(account["solde_initial"] or 0)

    dates = sorted({r.data["date_operation"] for r in valid_rows})
    refs = sorted({r.data["reference_bancaire"] for r in valid_rows if r.data.get("reference_bancaire")})
    existing = db.execute(
        text(
            "SELECT reference_bancaire, date_operation, libelle, montant_tnd "
            "FROM core.transactions WHERE tenant_id = :t AND "
            "((compte_id = :c AND date_operation = ANY(:dates)) OR reference_bancaire = ANY(:refs))"
        ),
        {**params, "dates": dates, "refs": refs},
    ).mappings().all()
    existing_refs = {e["reference_bancaire"] for e in existing if e["reference_bancaire"]}
    existing_keys = {
        (e["date_operation"], (e["libelle"] or "").strip().lower(), Decimal(e["montant_tnd"]))
        for e in existing
    }

    median = db.execute(
        text(
            "SELECT percentile_cont(0.5) WITHIN GROUP (ORDER BY abs(montant_tnd)) "
            "FROM core.transactions WHERE tenant_id = :t AND compte_id = :c"
        ),
        params,
    ).scalar()
    median = Decimal(str(median)) if median else None

    for row in valid_rows:
        d = row.data
        if last_date and d["date_operation"] < last_date:
            row.errors.append(
                f"date is before the account's last transaction ({last_date.isoformat()})"
            )
            continue
        key = (d["date_operation"], d["libelle"].strip().lower(), d["montant"])
        if (d.get("reference_bancaire") in existing_refs) or key in existing_keys:
            row.errors.append("already imported (same reference, or same date, label and amount)")
            continue
        if median and abs(d["montant"]) > 10 * median:
            row.warnings.append("unusually large amount for this account")

    return start_balance


@router.post("/transactions", dependencies=[Depends(rate_limit("import", 20, 600))])
def import_transactions(
    request: Request,
    account_id: int = Query(..., ge=1),
    dry_run: bool = Query(True, description="true = only check the file, nothing is written"),
    file: UploadFile = File(...),
    user: CurrentUser = Depends(get_tenant_user),
    db: Session = Depends(get_db),
):
    # The account must belong to the user's company. The row is locked so two imports
    # into the same account cannot mix their running balances.
    account = db.execute(
        text(
            "SELECT compte_id, solde_initial FROM core.comptes_bancaires "
            "WHERE compte_id = :c AND tenant_id = :t FOR UPDATE"
        ),
        {"c": account_id, "t": user.tenant_id},
    ).mappings().first()
    if not account:
        raise HTTPException(status_code=404, detail="Account not found")

    if not (file.filename or "").lower().endswith(".csv"):
        raise HTTPException(status_code=400, detail="Only .csv files are accepted")
    content = file.file.read(MAX_BYTES + 1)
    try:
        rows, meta = parse_csv(content)
    except ImportFormatError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    start_balance = Decimal(account["solde_initial"] or 0)
    valid = [r for r in rows if not r.errors]
    if valid:
        start_balance = check_against_database(db, user.tenant_id, account, valid)
        valid = [r for r in rows if not r.errors]

    imported = 0
    if valid and not dry_run:
        ordered = sorted(
            valid,
            key=lambda r: (r.data["date_operation"], r.data.get("heure_operation") or time.min, r.line),
        )
        balance = start_balance
        payload = []
        for r in ordered:
            d = r.data
            balance += d["montant"]
            payload.append(
                {
                    "t": user.tenant_id,  # from the token
                    "c": account_id,
                    "date_operation": d["date_operation"],
                    "heure_operation": d.get("heure_operation"),
                    "date_valeur": d.get("date_valeur") or d["date_operation"],
                    "reference_bancaire": d.get("reference_bancaire"),
                    "libelle": d["libelle"],
                    "montant": d["montant"],
                    "sens": "Crédit" if d["montant"] > 0 else "Débit",
                    "categorie": d.get("categorie"),
                    "mode_paiement": d.get("mode_paiement"),
                    "contrepartie": d.get("contrepartie"),
                    "solde": balance,
                }
            )
        db.execute(text(INSERT_SQL), payload)
        log_event(db, "transactions_imported", request=request, tenant_id=user.tenant_id,
                  user_id=user.user_id,
                  details={"account_id": account_id, "file": file.filename,
                           "imported": len(payload),
                           "rejected": sum(1 for r in rows if r.errors)})
        db.commit()
        imported = len(payload)
    else:
        db.rollback()  # dry run: write nothing, release the lock

    rejected = [r for r in rows if r.errors]
    warned = [r for r in rows if r.warnings and not r.errors]
    return {
        "dry_run": dry_run,
        "account_id": account_id,
        "file": file.filename,
        "delimiter": meta["delimiter"],
        "ignored_columns": meta["ignored_columns"],
        "total_rows": len(rows),
        "valid_rows": len(valid),
        "rejected_rows": len(rejected),
        "warning_rows": len(warned),
        "revenue": float(sum(r.data["montant"] for r in valid if r.data["montant"] > 0)),
        "expenses": float(-sum(r.data["montant"] for r in valid if r.data["montant"] < 0)),
        "imported": imported,
        "rejected": [
            {"line": r.line, "errors": r.errors, "data": r.raw} for r in rejected[:REPORT_LIMIT]
        ],
        "warnings": [{"line": r.line, "warnings": r.warnings} for r in warned[:REPORT_LIMIT]],
        "report_truncated": len(rejected) > REPORT_LIMIT or len(warned) > REPORT_LIMIT,
    }