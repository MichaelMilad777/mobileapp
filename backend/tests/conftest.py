import os
from datetime import datetime, timedelta, timezone

import httpx
import pytest
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import create_async_engine
from sqlalchemy.pool import StaticPool

from app import clock
from app.config import Settings
from app.db import Base, make_engine
from app.main import create_app
from app.v2_client import FakeV2Client

WEBHOOK = {"Authorization": "Bearer test-webhook-token"}


class Clock:
    def __init__(self):
        self.value = datetime(2026, 1, 10, 9, 0, tzinfo=timezone.utc)

    def __call__(self):
        return self.value

    def advance(self, **kw):
        self.value += timedelta(**kw)


class RecordingPusher:
    def __init__(self):
        self.sent = []

    async def send(self, db, user_id, title, body, data=None):
        self.sent.append((user_id, title))


@pytest.fixture
def time(monkeypatch):
    fake = Clock()
    monkeypatch.setattr(clock, "now", fake)
    return fake


async def _test_engine():
    """In-memory SQLite, or TEST_DATABASE_URL (MariaDB/MySQL with sql_migrations/*.sql already applied)."""
    url = os.environ.get("TEST_DATABASE_URL")
    if not url:
        engine = create_async_engine("sqlite+aiosqlite://", poolclass=StaticPool)
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        return engine
    if "test" not in (make_url(url).database or ""):
        raise RuntimeError("TEST_DATABASE_URL: the database name must contain 'test'; its rows are deleted")
    engine = make_engine(url)
    async with engine.begin() as conn:
        for table in Base.metadata.sorted_tables:
            await conn.execute(table.delete())
    return engine


@pytest.fixture
async def app(time):
    engine = await _test_engine()
    settings = Settings(_env_file=None, jwt_secret="x" * 40, v2_webhook_token="test-webhook-token", v2_fake=True,
                        otp_dev_echo=False, public_pay_base_url="")
    application = create_app(settings, engine=engine, v2=FakeV2Client(), pusher=RecordingPusher())
    yield application
    await engine.dispose()


@pytest.fixture
async def client(app):
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test/api/v1") as http:
        yield http


PROFILE = {"age": 30, "gender": "female", "weight_kg": 80, "height_cm": 165, "marital_status": "single",
           "governorate_id": 1, "area_id": 101, "address": "شارع 1", "health_consent": True}


class Actor:
    def __init__(self, app, client, phone):
        self.app, self.client, self.phone = app, client, phone

    async def login(self):
        r = await self.client.post("/auth/otp/request", json={"phone": self.phone})
        assert r.status_code == 204, r.text
        code = self.app.state.v2.sent_otps[-1][1]
        r = await self.client.post("/auth/otp/verify", json={"phone": self.phone, "code": code})
        assert r.status_code == 200, r.text
        self.tokens = r.json()
        self.id = self.tokens["user"]["id"]
        return self

    async def call(self, method, path, **kw):
        headers = {"Authorization": f"Bearer {self.tokens['access_token']}"}
        return await self.client.request(method, path, headers=headers, **kw)

    async def profile(self, **changes):
        r = await self.call("PUT", "/me/profile", json={**PROFILE, **changes})
        assert r.status_code == 200, r.text
        return r.json()

    async def subscribe(self, tier, event_id=None):
        r = await self.call("POST", "/subscriptions/checkout", json={"tier": tier, "payment_method": "instapay"})
        assert r.status_code == 201, r.text
        code = f"FAKE-{len(self.app.state.v2.orders)}"
        r = await self.client.post("/internal/v2/events", headers=WEBHOOK, json={
            "event_id": event_id or f"paid-{code}", "type": "order.paid", "data": {"order_code": code}})
        assert r.status_code == 200, r.text
        return code


@pytest.fixture
async def user(app, client):
    return await Actor(app, client, "01012345678").login()
