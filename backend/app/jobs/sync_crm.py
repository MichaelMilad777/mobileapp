"""Link new and unlinked accounts to their CRM customer, with their company-order package, without
the user opening the app. Linked accounts are recalculated once a day by run_daily.
Run every 15 minutes (also the backfill): python -m app.jobs.sync_crm"""
import asyncio
import logging

from ..models import User
from . import job_context, sync_accounts

log = logging.getLogger("app.jobs")


async def run(sessionmaker, v2) -> dict:
    return await sync_accounts(sessionmaker, v2, "sync_crm", User.crm_cust_code.is_(None))


async def main() -> None:
    async with job_context() as (_settings, sessionmaker, v2):
        log.info("sync_crm: %s", await run(sessionmaker, v2))


if __name__ == "__main__":
    asyncio.run(main())
