from datetime import timedelta

import pytest
from sqlalchemy import select

from app.jobs.run_daily import run
from app.models import NotificationSent, Subscription

from .conftest import WEBHOOK


async def _sub(app):
    async with app.state.sessionmaker() as db:
        return await db.scalar(select(Subscription).order_by(Subscription.id))


async def _daily(app):
    return await run(app.state.sessionmaker, app.state.pusher)


async def _me(user):
    r = await user.client.post("/auth/refresh", json={"refresh_token": user.tokens["refresh_token"]})
    user.tokens = r.json()
    return (await user.call("GET", "/me")).json()


async def test_checkout_needs_address(user):
    r = await user.call("POST", "/subscriptions/checkout", json={"tier": "pro", "payment_method": "instapay"})
    assert r.status_code == 400


async def test_checkout_paid_active_expired(app, user, client, time):
    await user.profile()
    r = await user.call("POST", "/subscriptions/checkout", json={"tier": "pro", "payment_method": "vodafone_cash"})
    assert r.status_code == 201 and r.json()["payment_url"].startswith("https://")
    assert (await _sub(app)).status == "awaiting_payment"
    me = await _me(user)
    assert me["tier"] == "free" and me["crm_linked"] is True
    assert app.state.v2.orders[0]["profile_snapshot"]["height_cm"] == 165

    event = {"event_id": "e1", "type": "order.paid", "data": {"order_code": "FAKE-1"}}
    assert (await client.post("/internal/v2/events", headers=WEBHOOK, json=event)).json() == {"status": "ok"}
    sub = await _sub(app)
    assert sub.status == "active" and sub.ends_at - sub.starts_at == timedelta(days=30)
    time.advance(days=2)
    assert (await client.post("/internal/v2/events", headers=WEBHOOK, json=event)).json() == {"status": "duplicate"}
    # A second event for the same order must not restart the 30 days either.
    await client.post("/internal/v2/events", headers=WEBHOOK, json={**event, "event_id": "e2"})
    assert (await _sub(app)).ends_at == sub.ends_at
    assert len(app.state.pusher.sent) == 1

    time.advance(days=28, seconds=1)
    assert (await _me(user))["tier"] == "free"  # even before the job runs
    assert (await _daily(app))["expired"] == 1
    assert (await _sub(app)).status == "expired"
    assert (await _me(user))["pending_modal"] == "expired"
    assert (await _me(user))["pending_modal"] is None


async def test_unknown_order_can_be_retried(user, client):
    event = {"event_id": "early", "type": "order.paid", "data": {"order_code": "FAKE-1"}}
    assert (await client.post("/internal/v2/events", headers=WEBHOOK, json=event)).status_code == 404
    await user.profile()
    await user.call("POST", "/subscriptions/checkout", json={"tier": "pro", "payment_method": "fawaterk"})
    assert (await client.post("/internal/v2/events", headers=WEBHOOK, json=event)).json() == {"status": "ok"}


async def test_reminders_deduped_four_touches(app, user, time):
    await user.profile()
    await user.subscribe("pro")
    app.state.pusher.sent.clear()
    modals = []
    for _ in range(33):
        await _daily(app)
        await _daily(app)
        modals.append((await _me(user))["pending_modal"])
        time.advance(days=1)
    assert [t for _, t in app.state.pusher.sent] == ["باقتك قربت تخلص", "جدّد باقتك", "آخر يوم في باقتك"]
    assert [m for m in modals if m] == ["renewal", "expired"]
    async with app.state.sessionmaker() as db:
        kinds = list(await db.scalars(select(NotificationSent.kind)))
    assert len(kinds) == len(set(kinds))


async def test_only_latest_subscription_is_reminded(app, user, time):
    await user.profile()
    await user.subscribe("pro")
    time.advance(days=26)
    await _me(user)
    await user.subscribe("plus")
    app.state.pusher.sent.clear()
    await _daily(app)
    assert app.state.pusher.sent == []
    time.advance(days=5)
    await _daily(app)
    assert (await _me(user))["pending_modal"] is None


async def _checkout(user, tier="pro", method="instapay"):
    return await user.call("POST", "/subscriptions/checkout", json={"tier": tier, "payment_method": method})


async def test_checkout_reuses_unpaid_order_for_a_day(app, user, time):
    await user.profile()
    first = (await _checkout(user)).json()
    time.advance(hours=23)
    await _me(user)
    assert (await _checkout(user)).json() == first
    assert len(app.state.v2.orders) == 1
    assert app.state.v2.orders[0]["idempotency_key"] == str(first["subscription_id"])
    other_method = (await _checkout(user, method="vodafone_cash")).json()
    other_tier = (await _checkout(user, tier="vip")).json()
    time.advance(hours=1, seconds=1)
    await _me(user)
    later = (await _checkout(user)).json()
    ids = {r["subscription_id"] for r in (first, other_method, other_tier, later)}
    assert len(ids) == 4 and len(app.state.v2.orders) == 4


async def test_checkout_retry_after_v2_failure_keeps_the_key(app, user):
    await user.profile()
    await _checkout(user, tier="plus")  # links the CRM customer
    app.state.v2.fail = True
    assert (await _checkout(user)).status_code == 502
    assert len((await user.call("GET", "/subscriptions")).json()) == 1  # unfinished row is hidden
    pending_id = (await _sub_by_tier(app, "pro")).id
    app.state.v2.fail = False
    r = await _checkout(user)
    assert r.status_code == 201 and r.json()["subscription_id"] == pending_id
    assert app.state.v2.orders[-1]["idempotency_key"] == str(pending_id)


async def _sub_by_tier(app, tier):
    async with app.state.sessionmaker() as db:
        return await db.scalar(select(Subscription).where(Subscription.tier == tier))


async def test_order_cancelled(app, user, client):
    await user.profile()
    first = (await _checkout(user)).json()
    event = {"event_id": "c1", "type": "order.cancelled", "data": {"order_code": "FAKE-1"}}
    assert (await client.post("/internal/v2/events", headers=WEBHOOK, json=event)).status_code == 200
    assert (await _sub(app)).status == "cancelled"
    assert (await _checkout(user)).json()["subscription_id"] != first["subscription_id"]


@pytest.mark.parametrize("returned,base,expected", [
    ("https://pay.v2.test/pay/t", "https://old.test", "https://pay.v2.test/pay/t"),
    ("/pay/t", "https://old.test/", "https://old.test/pay/t"),
])
async def test_payment_url_fallback_only_for_relative(app, user, caplog, returned, base, expected):
    async def create(payload, *, idempotency_key):
        return {"order_code": "X-1", "payment_url": returned}

    app.state.v2.create_app_order = create
    app.state.settings.public_pay_base_url = base
    await user.profile()
    assert (await _checkout(user)).json()["payment_url"] == expected
    assert ("relative payment_url" in caplog.text) == returned.startswith("/")
