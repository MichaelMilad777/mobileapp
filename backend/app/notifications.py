"""Deduped notification markers (app_notifications_sent), including one-shot modals."""
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from .models import NotificationSent, Subscription

MODAL_RENEWAL = "modal_renewal"
MODAL_EXPIRED = "modal_expired"


async def mark(db: AsyncSession, user_id: int, kind: str, ref: str) -> bool:
    """Commit a marker. False if it already existed. Commits the session."""
    db.add(NotificationSent(user_id=user_id, kind=kind, ref=ref))
    try:
        await db.commit()
        return True
    except IntegrityError:
        await db.rollback()
        return False


async def take_pending_modal(db: AsyncSession, user_id: int, active: list[Subscription]) -> str | None:
    """Return 'renewal' or 'expired' once. `active` is ordered by ends_at."""
    if active:
        kind, value, ref = MODAL_RENEWAL, "renewal", str(active[-1].id)
    else:
        kind, value = MODAL_EXPIRED, "expired"
        ref = await db.scalar(select(NotificationSent.ref).where(
            NotificationSent.user_id == user_id, NotificationSent.kind == kind)
            .order_by(NotificationSent.id.desc()).limit(1))
        if ref is None:
            return None
    flags = set(await db.scalars(select(NotificationSent.kind).where(
        NotificationSent.user_id == user_id, NotificationSent.ref == ref,
        NotificationSent.kind.in_([kind, kind + "_seen"]))))
    if kind not in flags or kind + "_seen" in flags:
        return None
    return value if await mark(db, user_id, kind + "_seen", ref) else None
