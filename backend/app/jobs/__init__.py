import logging
from contextlib import asynccontextmanager

from ..config import get_settings
from ..db import make_engine, make_sessionmaker
from ..v2_client import FakeV2Client, V2Client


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
