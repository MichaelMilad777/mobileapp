from sqlalchemy import func, select

from app import account
from app.db import Base
from app.jobs.run_daily import run
from app.models import OtpCode, PushToken, Subscription, User

from .conftest import PROFILE, Actor

TOKEN = "ExponentPushToken[abc123]"


async def _delete_token(app, user, purpose="delete_account"):
    assert (await user.client.post("/auth/otp/request", json={"phone": user.phone})).status_code == 204
    r = await user.client.post("/auth/otp/verify", json={
        "phone": user.phone, "code": app.state.v2.sent_otps[-1][1], "purpose": purpose})
    assert r.status_code == 200, r.text
    return r.json()


async def _delete(user, token):
    headers = {"Authorization": f"Bearer {user.tokens['access_token']}", "X-Delete-Token": token}
    return await user.client.delete("/me", headers=headers)


async def _fill(app, user):
    await user.profile()
    await user.subscribe("vip")
    today = (await user.call("GET", "/tracking/water/today")).json()["day"]
    plan = (await user.call("GET", "/plan/today")).json()
    for method, path, body in (
        ("POST", "/tracking/weight", {"weight_kg": 79}),
        ("POST", "/tracking/water", {"ml": 250}),
        ("POST", "/tracking/steps/sync", {"days": [{"day": today, "steps": 10}], "source": "health"}),
        ("POST", "/followups", {"weight_kg": 78}),
        ("PUT", "/cycle", {"last_period_start": today, "cycle_length_days": 28, "period_length_days": 5}),
        ("POST", "/plan/check", {"day": plan["day"], "item_key": "demo-1", "checked": True}),
        ("POST", "/chat/messages", {"body": "hi"}),
        ("POST", "/requests", {"kind": "inquiry", "body": "x"}),
        ("POST", "/push/register", {"expo_token": TOKEN, "platform": "ios"}),
    ):
        r = await user.call(method, path, json=body)
        assert r.status_code < 300, (path, r.text)


async def _count(db, model, **where):
    return await db.scalar(select(func.count()).select_from(model).filter_by(**where))


def test_every_user_table_is_covered():
    keyed = {m.class_ for m in Base.registry.mappers if "user_id" in m.columns}
    assert keyed == set(account.PERSONAL_TABLES) | {Subscription}


async def test_delete_account(app, client, user):
    other = await Actor(app, client, "01112345678").login()
    await other.profile()
    await _fill(app, user)
    token = (await _delete_token(app, user))["delete_token"]
    old_refresh = user.tokens["refresh_token"]
    assert (await _delete(user, token)).status_code == 204

    async with app.state.sessionmaker() as db:
        for model in account.PERSONAL_TABLES:
            assert await _count(db, model, user_id=user.id) == 0, model.__tablename__
        assert await _count(db, OtpCode, normalized_phone=user.phone) == 0
        row = await db.get(User, user.id)
        assert row.is_deleted and row.crm_cust_code is None and row.last_login_at is None
        assert user.phone not in row.phone + row.normalized_phone
        sub = await db.scalar(select(Subscription))
        assert (sub.user_id, sub.status, sub.crm_order_code, sub.payment_url) == (user.id, "active", "FAKE-1", "")
    assert (await user.call("GET", "/me")).status_code == 401
    assert (await client.post("/auth/refresh", json={"refresh_token": old_refresh})).status_code == 401
    assert (await other.call("GET", "/me")).json()["profile"]["data"]["weight_kg"] == PROFILE["weight_kg"]
    assert (await run(app.state.sessionmaker, app.state.pusher))["reminders"] == 0

    again = await Actor(app, client, user.phone).login()  # same number, brand new account
    assert again.id != user.id and again.tokens["is_new"] is True
    assert (await again.call("GET", "/me")).json()["profile"] is None


async def test_delete_needs_a_fresh_confirmation(app, client, user, time):
    assert (await _delete(user, "")).status_code == 400
    assert (await _delete(user, user.tokens["access_token"])).status_code == 400
    other = await Actor(app, client, "01112345678").login()
    other_token = (await _delete_token(app, other))["delete_token"]
    assert (await _delete(user, other_token)).status_code == 400

    time.advance(minutes=16)  # past the OTP send window
    response = await _delete_token(app, user)
    assert response["expires_in"] == 600 and "access_token" not in response
    # A delete token is not an access token.
    r = await client.get("/me", headers={"Authorization": f"Bearer {response['delete_token']}"})
    assert r.status_code == 401
    time.advance(minutes=10, seconds=1)
    r = await client.post("/auth/refresh", json={"refresh_token": user.tokens["refresh_token"]})
    user.tokens = r.json()
    assert (await _delete(user, response["delete_token"])).status_code == 400
    assert (await user.call("GET", "/me")).status_code == 200


async def test_delete_purpose_never_creates_an_account(app, client):
    await client.post("/auth/otp/request", json={"phone": "01012345678"})
    r = await client.post("/auth/otp/verify", json={
        "phone": "01012345678", "code": app.state.v2.sent_otps[-1][1], "purpose": "delete_account"})
    assert r.status_code == 404
    async with app.state.sessionmaker() as db:
        assert await _count(db, User) == 0


async def test_logout_removes_the_push_token(app, client, user):
    await user.call("POST", "/push/register", json={"expo_token": TOKEN, "platform": "android"})
    r = await client.post("/auth/logout", json={"refresh_token": user.tokens["refresh_token"], "expo_token": TOKEN})
    assert r.status_code == 204
    async with app.state.sessionmaker() as db:
        assert await _count(db, PushToken) == 0


async def test_app_config_is_public(app, client):
    r = await client.get("/app-config")
    assert r.status_code == 200 and r.json()["privacy_policy_url"] is None and len(r.json()["tiers"]) == 4
    app.state.settings.privacy_policy_url = "https://example.test/privacy"
    app.state.settings.terms_url = "https://example.test/terms"
    data = (await client.get("/app-config")).json()
    assert (data["privacy_policy_url"], data["terms_url"]) == ("https://example.test/privacy",
                                                               "https://example.test/terms")
