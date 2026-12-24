"""Packages granted for delivered company orders."""
from datetime import timedelta

import pytest
from sqlalchemy import select

from app import clock, tiers
from app.jobs import run_daily, sync_crm
from app.models import Subscription, User


def answer(*orders, cust_code=7):
    """orders: (amount, days_ago) pairs, as v2 returns them."""
    rows = sorted(((clock.now() - timedelta(days=d), a) for a, d in orders), key=lambda r: r[0])
    stamps = [t.strftime("%Y-%m-%dT%H:%M:%SZ") for t, _ in rows]
    return {"cust_code": cust_code,
            "orders": [{"order_code": str(i), "amount": a, "delivered_at": s}
                       for i, (s, (_, a)) in enumerate(zip(stamps, rows))],
            "total": sum(a for _, a in rows), "last_delivered_at": stamps[-1] if stamps else None}


async def rows(app, **where):
    async with app.state.sessionmaker() as db:
        return list(await db.scalars(select(Subscription).filter_by(**where).order_by(Subscription.id)))


async def me(user, time, **advance):
    """/me after letting the hourly check become due."""
    time.advance(**(advance or {"hours": 1, "minutes": 1}))
    user.tokens = (await user.client.post("/auth/refresh",
                                          json={"refresh_token": user.tokens["refresh_token"]})).json()
    r = await user.call("GET", "/me")
    assert r.status_code == 200, r.text
    return r.json()


@pytest.mark.parametrize("total,tier", [(0, None), (1499, None), (1499.99, None), (1500, "pro"), (2999, "pro"),
                                        (3000, "plus"), (4999, "plus"), (5000, "vip"), (9000, "vip")])
def test_thresholds(total, tier):
    assert tiers.tier_for_total(total) == tier


@pytest.mark.parametrize("total,tier", [(1499, "free"), (1500, "pro"), (3000, "plus"), (5000, "vip")])
async def test_me_applies_the_package(app, user, time, total, tier):
    app.state.v2.entitlement = answer((total, 1))
    body = await me(user, time)
    assert body["tier"] == tier and body["crm_linked"] is True
    assert body["tier_source"] == (None if tier == "free" else "crm")
    assert len(await rows(app)) == (0 if tier == "free" else 1)


async def test_sum_of_orders_and_period_from_the_last_delivery(app, user, time):
    app.state.v2.entitlement = answer((1600, 20), (1500, 4))
    body = await me(user, time)
    assert body["tier"] == "plus"
    [sub] = await rows(app)
    assert (sub.source, sub.payment_method, sub.status, sub.crm_order_code) == (
        "crm", "crm", "active", f"crm-{user.id}")
    assert abs(sub.ends_at - (clock.now() + timedelta(days=26))) < timedelta(hours=2)
    assert abs(sub.starts_at - (clock.now() - timedelta(days=20))) < timedelta(hours=2)
    [out] = body["subscriptions"]
    assert out["source"] == "crm" and out["payment_url"] is None
    listed = (await user.call("GET", "/subscriptions")).json()
    assert [(s["source"], s["tier"]) for s in listed] == [("crm", "plus")]
    assert (await user.call("GET", "/plan/today")).status_code == 200


async def test_login_checks_and_is_never_blocked_by_v2(app, user, time):
    v2 = app.state.v2
    assert v2.entitlement_calls == [user.id]  # the login in the fixture
    v2.entitlement = answer((3000, 1))
    time.advance(minutes=20)
    await user.login()  # a login checks even inside the hour
    [sub] = await rows(app)
    assert sub.tier == "plus"

    async def down(*args):
        raise RuntimeError("v2 is down")

    v2.crm_entitlement = down
    time.advance(minutes=20)
    await user.login()
    assert (await me(user, time))["tier"] == "plus"
    assert [(s.tier, s.status) for s in await rows(app)] == [("plus", "active")]


async def test_bad_answer_keeps_the_state(app, user, time):
    app.state.v2.entitlement = answer((1500, 1))
    await me(user, time)
    app.state.v2.entitlement = {"unexpected": True}
    assert (await me(user, time))["tier"] == "pro"


async def test_hourly_throttle_and_shorter_retry_after_failure(app, user, time):
    v2 = app.state.v2
    calls = v2.entitlement_calls
    await me(user, time, minutes=30)
    assert len(calls) == 1
    await me(user, time, minutes=31)
    assert len(calls) == 2
    v2.fail = True
    await me(user, time)
    v2.fail = False
    await me(user, time, minutes=2)
    assert len(calls) == 2
    await me(user, time, minutes=4)
    assert len(calls) == 3


async def test_one_crm_row_upgraded_expired_and_revived(app, user, time):
    v2 = app.state.v2
    v2.entitlement = answer((1500, 1))
    await me(user, time)
    v2.entitlement = answer((1500, 1), (3500, 0))
    assert (await me(user, time))["tier"] == "vip"
    v2.entitlement = answer((1000, 1))  # an order was returned
    body = await me(user, time)
    assert (body["tier"], body["tier_source"], body["subscriptions"]) == ("free", None, [])
    [sub] = await rows(app)
    assert sub.status == "expired" and sub.ends_at <= clock.now()
    v2.entitlement = answer()
    await me(user, time)
    v2.entitlement = answer((3000, 0))
    assert (await me(user, time))["tier"] == "plus"
    assert [(s.id, s.status) for s in await rows(app)] == [(sub.id, "active")]


async def test_stored_cust_code_is_not_replaced(app, user, time):
    async with app.state.sessionmaker() as db:
        (await db.get(User, user.id)).crm_cust_code = "99"
        await db.commit()
    app.state.v2.entitlement = answer((1500, 1), cust_code=7)
    await me(user, time)
    async with app.state.sessionmaker() as db:
        assert (await db.get(User, user.id)).crm_cust_code == "99"


@pytest.mark.parametrize("app_tier,crm_total,tier,source", [
    ("vip", 1500, "vip", "app"), ("pro", 5000, "vip", "crm"), ("plus", 3000, "plus", "app")])
async def test_highest_of_app_and_crm(app, user, time, app_tier, crm_total, tier, source):
    await user.profile()
    await user.subscribe(app_tier)
    app.state.v2.entitlement = answer((crm_total, 1))
    body = await me(user, time)
    assert (body["tier"], body["tier_source"]) == (tier, source)
    assert sorted(s["source"] for s in body["subscriptions"]) == ["app", "crm"]
    app.state.v2.entitlement = answer()
    body = await me(user, time)
    assert (body["tier"], body["tier_source"]) == (app_tier, "app")  # the paid one is untouched


async def test_daily_job_rechecks_before_reminding(app, user, time):
    v2 = app.state.v2
    v2.entitlement = answer((1500, 29))  # one day left
    await me(user, time)
    v2.entitlement = answer((1500, 29), (100, 0))  # a new delivery the app has not seen
    result = await run_daily.run(app.state.sessionmaker, app.state.pusher, v2)
    assert result == {"reminders": 0, "expired": 0}


async def test_each_crm_period_reminds_once(app, user, time):
    v2 = app.state.v2
    v2.entitlement = answer((1500, 25))
    await me(user, time)
    job = (app.state.sessionmaker, app.state.pusher, v2)
    assert (await run_daily.run(*job))["reminders"] == 1
    assert (await run_daily.run(*job))["reminders"] == 0
    time.advance(days=20)
    v2.entitlement = answer((1500, 25))  # a later order, again five days from its end
    assert (await run_daily.run(*job))["reminders"] == 1


async def test_deleting_the_account_ends_the_crm_package(app, user, time):
    app.state.v2.entitlement = answer((1500, 1))
    await me(user, time)
    r = await user.client.post("/auth/otp/request", json={"phone": user.phone})
    assert r.status_code == 204
    r = await user.client.post("/auth/otp/verify", json={
        "phone": user.phone, "code": app.state.v2.sent_otps[-1][1], "purpose": "delete_account"})
    token = r.json()["delete_token"]
    r = await user.client.request("DELETE", "/me", headers={
        "Authorization": f"Bearer {user.tokens['access_token']}", "X-Delete-Token": token})
    assert r.status_code == 204, r.text
    assert [s.status for s in await rows(app)] == ["expired"]


async def test_daily_job_refreshes_linked_accounts_far_from_their_end(app, user, time):
    v2 = app.state.v2
    v2.entitlement = answer((1500, 1))
    await me(user, time)
    v2.entitlement = answer((5000, 1))
    await run_daily.run(app.state.sessionmaker, app.state.pusher, v2)
    assert [(s.tier, s.status) for s in await rows(app)] == [("vip", "active")]


async def test_daily_job_gives_a_linked_account_its_first_package(app, time):
    [user_id] = await add_users(app, 5, cust_code="7")
    app.state.v2.entitlement = answer((1500, 1))
    await run_daily.run(app.state.sessionmaker, app.state.pusher, app.state.v2)
    [sub] = await rows(app, user_id=user_id)
    assert (sub.tier, sub.status) == ("pro", "active")


async def test_daily_job_reminds_and_expires_when_v2_is_down(app, user, time):
    v2 = app.state.v2
    v2.entitlement = answer((1500, 25))
    await me(user, time)
    v2.fail = True
    job = (app.state.sessionmaker, app.state.pusher, v2)
    assert await run_daily.run(*job) == {"reminders": 1, "expired": 0}
    time.advance(days=6)
    assert await run_daily.run(*job) == {"reminders": 0, "expired": 1}


async def add_users(app, *checked_ago, deleted=False, cust_code=None):
    """Accounts that never logged in here; None = never checked, else minutes since the last check."""
    async with app.state.sessionmaker() as db:
        users = []
        for ago in checked_ago:
            n = len(users) + (50 if deleted else 0)
            users.append(User(phone=f"+2010000000{n:02}", normalized_phone=f"010000000{n:02}", is_deleted=deleted,
                              crm_cust_code=cust_code,
                              crm_checked_at=None if ago is None else clock.now() - timedelta(minutes=ago)))
            db.add(users[-1])
        await db.commit()
        return [u.id for u in users]


async def test_sync_job_links_a_user_who_never_opened_the_app(app, time):
    [user_id] = await add_users(app, None)
    app.state.v2.entitlement = answer((3000, 1))
    assert await sync_crm.run(app.state.sessionmaker, app.state.v2) == {"checked": 1, "failed": 0}
    [sub] = await rows(app, user_id=user_id)
    assert (sub.source, sub.tier, sub.status) == ("crm", "plus", "active")
    async with app.state.sessionmaker() as db:
        assert (await db.get(User, user_id)).crm_cust_code == "7"


async def test_sync_job_skips_deleted_users_and_takes_never_checked_first(app, time):
    recent, stale, never = await add_users(app, 5, 120, None)
    await add_users(app, None, deleted=True)
    app.state.v2.entitlement = answer(cust_code=None)  # not found in the CRM: stays unlinked
    assert await sync_crm.run(app.state.sessionmaker, app.state.v2) == {"checked": 3, "failed": 0}
    assert app.state.v2.entitlement_calls == [never, stale, recent]
    assert await sync_crm.run(app.state.sessionmaker, app.state.v2) == {"checked": 3, "failed": 0}


async def test_sync_job_leaves_linked_accounts_alone(app, time):
    await add_users(app, None, cust_code="7")
    assert await sync_crm.run(app.state.sessionmaker, app.state.v2) == {"checked": 0, "failed": 0}
    assert app.state.v2.entitlement_calls == []


async def test_sync_job_stops_after_three_failures_in_a_row(app, time):
    ids = await add_users(app, None, None, None, None, None)
    calls = []

    async def down(user_id, phone):
        calls.append(user_id)
        raise RuntimeError("v2 is down")

    app.state.v2.crm_entitlement = down
    assert await sync_crm.run(app.state.sessionmaker, app.state.v2) == {"checked": 0, "failed": 3}
    assert calls == ids[:3]


async def test_sync_job_goes_on_after_a_failure(app, time):
    ids = await add_users(app, None, None, None, None, None, None)
    bad, calls = {ids[0], ids[1], ids[3], ids[4]}, []

    async def flaky(user_id, phone):
        calls.append(user_id)
        if user_id in bad:
            raise RuntimeError("boom")
        return answer()

    app.state.v2.crm_entitlement = flaky
    assert await sync_crm.run(app.state.sessionmaker, app.state.v2) == {"checked": 2, "failed": 4}
    assert calls == ids
