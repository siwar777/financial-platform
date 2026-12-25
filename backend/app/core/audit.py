import json

from fastapi import Request
from sqlalchemy import text
from sqlalchemy.orm import Session


def log_event(
    db: Session,
    action: str,
    *,
    request: Request | None = None,
    tenant_id: int | None = None,
    user_id: int | None = None,
    details: dict | None = None,
) -> None:
    """Writes an audit event in the CURRENT transaction (the caller commits).
    Never put passwords or secrets in `details`."""
    ip = request.client.host if request is not None and request.client else None
    db.execute(
        text(
            "INSERT INTO core.audit_log (tenant_id, user_id, action, details, ip_address) "
            "VALUES (:t, :u, :a, CAST(:d AS jsonb), :ip)"
        ),
        {
            "t": tenant_id,
            "u": user_id,
            "a": action,
            "d": json.dumps(details or {}, default=str),
            "ip": ip,
        },
    )