from . import clock
from .models import ProfileVersion, Subscription, User


def user_out(user: User) -> dict:
    return {"id": user.id, "phone": user.phone, "normalized_phone": user.normalized_phone,
            "created_at": user.created_at}


def profile_out(row: ProfileVersion | None) -> dict | None:
    if row is None:
        return None
    return {"version": row.version, "source": row.source, "created_at": row.created_at, "data": row.data}


def subscription_out(s: Subscription) -> dict:
    status = s.status
    if status == "active" and s.ends_at <= clock.now():
        status = "expired"  # the daily job has not run yet
    return {"id": s.id, "tier": s.tier, "status": status, "payment_method": s.payment_method,
            "payment_url": s.payment_url if status == "awaiting_payment" else None,
            "order_code": s.crm_order_code, "source": s.source, "starts_at": s.starts_at, "ends_at": s.ends_at,
            "created_at": s.created_at}


def row_out(row, *fields: str) -> dict:
    return {f: getattr(row, f) for f in fields}
