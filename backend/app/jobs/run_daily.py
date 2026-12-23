"""Renewal reminders and expiry. Run once a day: python -m app.jobs.run_daily"""
import asyncio
import logging
from datetime import timedelta

from sqlalchemy import select

from .. import clock, crm_entitlement, notifications
from ..config import get_settings
from ..db import make_engine, make_sessionmaker
from ..models import Subscription, User
from ..push import make_pusher
from ..v2_client import FakeV2Client, V2Client

log = logging.getLogger("app.jobs")

REMINDERS = {
    "renew_7d": ("باقتك قربت تخلص", "فاضل أسبوع على انتهاء باقتك. جدّدها عشان تكمل من غير توقف."),
    "renew_3d": ("جدّد باقتك", "فاضل ٣ أيام على انتهاء باقتك."),
    "renew_last": ("آخر يوم في باقتك", "جدّد النهارده عشان ميزاتك متتوقفش."),
}


def _stage(days_left: int) -> str | None:
    # Windows, not exact days, so a skipped run still sends the current stage (once).
    if days_left <= 1:
        return "renew_last"
    if days_left <= 3:
        return "renew_3d"
    if days_left <= 7:
        return "renew_7d"
    return None


async def refresh_crm(sessionmaker, v2) -> None:
    """Re-check company packages close to their end, so a newer delivery is not reported as a renewal."""
    async with sessionmaker() as db:
        user_ids = list(await db.scalars(select(Subscription.user_id).where(
            Subscription.source == "crm", Subscription.status == "active",
            Subscription.ends_at <= clock.now() + timedelta(days=8))))
    for user_id in user_ids:
        async with sessionmaker() as db:
            user = await db.get(User, user_id)
            if user is not None and not user.is_deleted:
                await crm_entitlement.sync(db, v2, user, force=True)


async def run(sessionmaker, pusher, v2=None) -> dict:
    if v2 is not None:
        await refresh_crm(sessionmaker, v2)
    now, today = clock.now(), clock.today()
    async with sessionmaker() as db:
        rows = (await db.execute(select(
            Subscription.id, Subscription.user_id, Subscription.ends_at, Subscription.source
        ).where(Subscription.status == "active").order_by(Subscription.ends_at, Subscription.id))).all()
        deleted = set(await db.scalars(select(User.id).where(User.is_deleted.is_(True))))
        latest = {r.user_id: r for r in rows if r.ends_at > now and r.user_id not in deleted}
        expired = [r for r in rows if r.ends_at <= now]
        sent = 0
        for row in latest.values():
            stage = _stage((clock.cairo_date(row.ends_at) - today).days)
            ref = notifications.ref_of(row.id, row.source, row.ends_at)
            if not stage or not await notifications.mark(db, row.user_id, stage, ref):
                continue
            if stage == "renew_3d":
                await notifications.mark(db, row.user_id, notifications.MODAL_RENEWAL, ref)
            await pusher.send(db, row.user_id, *REMINDERS[stage], {"type": "renewal"})
            sent += 1

        newest_expired = {r.user_id: r for r in expired}
        for user_id, row in newest_expired.items():
            if user_id not in latest and user_id not in deleted:  # still covered by another subscription: no "expired" modal
                await notifications.mark(db, user_id, notifications.MODAL_EXPIRED,
                                         notifications.ref_of(row.id, row.source, row.ends_at))
        for row in expired:
            sub = await db.get(Subscription, row.id)
            sub.status = "expired"
        await db.commit()
    return {"reminders": sent, "expired": len(expired)}


async def main() -> None:
    logging.basicConfig(level=logging.INFO)
    settings = get_settings()
    engine = make_engine(settings.database_url)
    v2 = FakeV2Client() if settings.v2_fake else V2Client(settings.v2_urls, settings.v2_service_token)
    try:
        log.info("run_daily: %s", await run(make_sessionmaker(engine), make_pusher(settings.send_push), v2))
    finally:
        await v2.close()
        await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())
