import logging
from contextlib import asynccontextmanager

from sqlalchemy import select

from .. import crm_entitlement
from ..config import get_settings
from ..db import make_engine, make_sessionmaker
from ..models import User
from ..v2_client import FakeV2Client, V2Client

log = logging.getLogger("app.jobs")

MAX_CONSECUTIVE_FAILURES = 3  # v2 is down: do not wait for the timeout of every user


async def sync_accounts(sessionmaker, v2, job: str, *where) -> dict:
    """Check the CRM orders of every live account matching `where`, never checked and oldest first."""
    async with sessionmaker() as db:
        user_ids = list(await db.scalars(
            select(User.id)
            .where(User.is_deleted.is_(False), *where)
            .order_by(User.crm_checked_at.is_not(None), User.crm_checked_at, User.id)))
    checked = failed = in_a_row = 0
    for user_id in user_ids:
        async with sessionmaker() as db:
            user = await db.get(User, user_id)
            if user is None or user.is_deleted:
                continue
            ok = await crm_entitlement.sync(db, v2, user, force=True)
        if ok:
            checked, in_a_row = checked + 1, 0
            continue
        failed, in_a_row = failed + 1, in_a_row + 1
        if in_a_row >= MAX_CONSECUTIVE_FAILURES:
            log.warning("%s: stopped after %s failures in a row", job, in_a_row)
            break
    return {"checked": checked, "failed": failed}


@asynccontextmanager
async def job_context():
    """What a scheduled job needs: (settings, sessionmaker, v2 client), closed afterwards."""
    logging.basicConfig(level=logging.INFO)
    settings = get_settings()
    engine = make_engine(settings.database_url)
    v2 = FakeV2Client() if settings.v2_fake else V2Client(settings.v2_urls, settings.v2_service_token)
    try:
        yield settings, make_sessionmaker(engine), v2
    finally:
        await v2.close()
        await engine.dispose()
