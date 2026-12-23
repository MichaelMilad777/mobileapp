"""Link accounts to their CRM customer and refresh the company-order package without the user
opening the app. Run every 15 minutes (also the backfill): python -m app.jobs.sync_crm"""
import asyncio
import logging

from sqlalchemy import or_, select

from .. import clock, crm_entitlement
from ..models import User
from . import job_context

log = logging.getLogger("app.jobs")

MAX_CONSECUTIVE_FAILURES = 3  # v2 is down: do not wait for the timeout of every user


async def run(sessionmaker, v2) -> dict:
    due_before = clock.now() - crm_entitlement.CHECK_EVERY
    async with sessionmaker() as db:
        user_ids = list(await db.scalars(
            select(User.id)
            .where(User.is_deleted.is_(False),
                   or_(User.crm_checked_at.is_(None), User.crm_checked_at <= due_before))
            .order_by(User.crm_checked_at.is_not(None), User.crm_checked_at, User.id)))
    checked = failed = in_a_row = 0
    for user_id in user_ids:
        async with sessionmaker() as db:
            user = await db.get(User, user_id)
            if user is None or user.is_deleted:
                continue
            ok = await crm_entitlement.sync(db, v2, user)
        if ok:
            checked, in_a_row = checked + 1, 0
            continue
        failed, in_a_row = failed + 1, in_a_row + 1
        if in_a_row >= MAX_CONSECUTIVE_FAILURES:
            log.warning("sync_crm: stopped after %s failures in a row", in_a_row)
            break
    return {"checked": checked, "failed": failed}


async def main() -> None:
    async with job_context() as (_settings, sessionmaker, v2):
        log.info("sync_crm: %s", await run(sessionmaker, v2))


if __name__ == "__main__":
    asyncio.run(main())
