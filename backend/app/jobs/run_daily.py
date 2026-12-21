"""Renewal reminders and expiry. Run once a day: python -m app.jobs.run_daily"""
import asyncio
import logging

from sqlalchemy import select

from .. import clock, notifications
from ..config import get_settings
from ..db import make_engine, make_sessionmaker
from ..models import Subscription, User
from ..push import make_pusher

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


async def run(sessionmaker, pusher) -> dict:
    now, today = clock.now(), clock.today()
    async with sessionmaker() as db:
        rows = (await db.execute(select(
            Subscription.id, Subscription.user_id, Subscription.ends_at
        ).where(Subscription.status == "active").order_by(Subscription.ends_at, Subscription.id))).all()
        deleted = set(await db.scalars(select(User.id).where(User.is_deleted.is_(True))))
        latest = {r.user_id: r for r in rows if r.ends_at > now and r.user_id not in deleted}
        expired = [r for r in rows if r.ends_at <= now]
        sent = 0
        for row in latest.values():
            stage = _stage((clock.cairo_date(row.ends_at) - today).days)
            if not stage or not await notifications.mark(db, row.user_id, stage, str(row.id)):
                continue
            if stage == "renew_3d":
                await notifications.mark(db, row.user_id, notifications.MODAL_RENEWAL, str(row.id))
            await pusher.send(db, row.user_id, *REMINDERS[stage], {"type": "renewal"})
            sent += 1

        newest_expired = {r.user_id: r for r in expired}
        for user_id, row in newest_expired.items():
            if user_id not in latest and user_id not in deleted:  # still covered by another subscription: no "expired" modal
                await notifications.mark(db, user_id, notifications.MODAL_EXPIRED, str(row.id))
        for row in expired:
            sub = await db.get(Subscription, row.id)
            sub.status = "expired"
        await db.commit()
    return {"reminders": sent, "expired": len(expired)}


async def main() -> None:
    logging.basicConfig(level=logging.INFO)
    settings = get_settings()
    engine = make_engine(settings.database_url)
    try:
        log.info("run_daily: %s", await run(make_sessionmaker(engine), make_pusher(settings.send_push)))
    finally:
        await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())
