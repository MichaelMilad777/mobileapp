"""A package for customers who buy from the company: delivered CRM orders of the last 30 days.

v2 returns the orders (docs/v2-contract.md); this server turns them into the user's single
``source='crm'`` subscription row. It lasts 30 days from the delivery of the latest order.
"""
import asyncio
import logging
from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from . import clock, tiers
from .deps import lock_user
from .models import Subscription, User

log = logging.getLogger("app.crm")

CHECK_EVERY = timedelta(hours=1)
RETRY_AFTER_FAILURE = timedelta(minutes=5)
TIMEOUT_SECONDS = 6  # login and /me wait for this call


def _time(value: str) -> datetime:
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)


async def sync(db: AsyncSession, v2, user: User, *, force: bool = False) -> bool:
    """Refresh the CRM package, at most once an hour unless forced. Commits; never raises.

    When v2 cannot answer, the stored state is kept. Returns False if the check failed.
    """
    now = clock.now()
    if not force and user.crm_checked_at and now - user.crm_checked_at < CHECK_EVERY:
        return True
    try:
        await db.commit()  # no transaction stays open while waiting for v2
        try:
            answer = await asyncio.wait_for(
                v2.crm_entitlement(user.id, user.normalized_phone), TIMEOUT_SECONDS)
            total = float(answer["total"])
            times = [_time(o["delivered_at"]) for o in answer["orders"]]
            last = _time(answer["last_delivered_at"]) if answer["last_delivered_at"] else None
            cust_code = answer["cust_code"]
        except Exception as exc:
            log.warning("CRM orders check failed for user %s (%s)", user.id, type(exc).__name__)
            # Not on every request while v2 is down, but sooner than the normal hour.
            user.crm_checked_at = now - CHECK_EVERY + RETRY_AFTER_FAILURE
            await db.commit()
            return False
        await lock_user(db, user.id)
        await db.refresh(user)
        if user.is_deleted:
            await db.commit()
            return True
        await _store(db, user.id, total, min(times, default=None), last)
        if cust_code is not None and not user.crm_cust_code:
            user.crm_cust_code = str(cust_code)
        user.crm_checked_at = now
        await db.commit()
        return True
    except Exception:
        log.exception("CRM package update failed for user %s", user.id)
        await db.rollback()
        await db.refresh(user)
        return False


async def _store(db: AsyncSession, user_id: int, total: float, first: datetime | None,
                 last: datetime | None) -> None:
    now = clock.now()
    code = f"crm-{user_id}"
    row = await db.scalar(select(Subscription).where(Subscription.crm_order_code == code))
    tier = tiers.tier_for_total(total)
    ends_at = last + timedelta(days=tiers.SUBSCRIPTION_DAYS) if last else None
    if tier is None or ends_at is None or ends_at <= now:
        if row is not None and row.status == "active":
            row.status = "expired"
            row.ends_at = min(row.ends_at, now)
        return
    if row is None:
        row = Subscription(user_id=user_id, crm_order_code=code, source="crm", payment_method="crm",
                           payment_url="", created_at=now)
        db.add(row)
    row.tier, row.status, row.starts_at, row.ends_at = tier, "active", first, ends_at
