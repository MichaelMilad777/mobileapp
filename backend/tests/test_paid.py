import pytest

from app.routers.internal import DELIVERY_PUSH

from .conftest import WEBHOOK

REQUEST = {"kind": "complaint", "body": "الطرد اتأخر"}


@pytest.mark.parametrize("method,path,body", [
    ("GET", "/plan/today", None), ("POST", "/plan/check", {"day": "2026-01-01", "item_key": "a", "checked": True}),
    ("GET", "/followups", None), ("POST", "/followups", {"weight_kg": 70}), ("GET", "/cycle", None),
    ("GET", "/cycle/insight", None), ("GET", "/requests", None), ("POST", "/requests", REQUEST),
    ("GET", "/chat/messages", None), ("POST", "/chat/messages", {"body": "hi"}),
])
async def test_free_is_gated_with_upgrade_hint(user, method, path, body):
    r = await user.call(method, path, json=body)
    assert r.status_code == 403
    assert r.json()["upgrade"]["required_tier"] in ("pro", "plus") and "باقة" in r.json()["detail"]


async def test_pro_has_no_chat_plus_does(user, time):
    await user.profile()
    await user.subscribe("pro")
    assert (await user.call("GET", "/plan/today")).status_code == 200
    r = await user.call("GET", "/chat/messages")
    assert r.status_code == 403 and r.json()["upgrade"]["required_tier"] == "plus"
    await user.subscribe("vip")
    assert (await user.call("POST", "/chat/messages", json={"body": "أهلاً"})).status_code == 201
    assert len((await user.call("GET", "/chat/messages")).json()) == 1
    assert (await user.call("GET", "/me")).json()["tier"] == "vip"


@pytest.mark.parametrize("tier", ["plus", "vip"])
async def test_requests_unlimited_above_pro(user, tier):
    await user.profile()
    await user.subscribe(tier)
    for _ in range(3):
        assert (await user.call("POST", "/requests", json=REQUEST)).status_code == 201


async def test_one_request_per_rolling_week(app, user, client, time):
    await user.profile()
    await user.subscribe("pro")
    assert (await user.call("POST", "/requests", json=REQUEST)).status_code == 201
    time.advance(days=6, hours=23)
    await _relogin(user)
    assert (await user.call("POST", "/requests", json=REQUEST)).status_code == 429
    time.advance(hours=1, seconds=1)
    await _relogin(user)
    assert (await user.call("POST", "/requests", json=REQUEST)).status_code == 201


async def _relogin(user):
    r = await user.client.post("/auth/refresh", json={"refresh_token": user.tokens["refresh_token"]})
    user.tokens = r.json()


async def test_plan_checklist(user):
    await user.profile()
    await user.subscribe("pro")
    plan = (await user.call("GET", "/plan/today")).json()
    check = {"day": plan["day"], "item_key": plan["items"][0]["item_key"], "checked": True}
    for _ in range(2):
        assert (await user.call("POST", "/plan/check", json=check)).status_code == 200
    assert (await user.call("GET", "/plan/today")).json()["items"][0]["checked"] is True
    await user.call("POST", "/plan/check", json={**check, "checked": False})
    assert (await user.call("GET", "/plan/today")).json()["items"][0]["checked"] is False


async def test_followup_writes_weight_log(user):
    await user.profile()
    await user.subscribe("pro")
    r = await user.call("POST", "/followups", json={"weight_kg": 77, "measurements_changed": True,
                                                     "measurements": {"waist_cm": 80}})
    assert r.status_code == 201 and r.json()["measurements"] == {"waist_cm": 80}
    assert (await user.call("GET", "/tracking/weight")).json()[0]["source"] == "followup"


async def test_cycle_women_only(user):
    await user.profile(gender="male")
    await user.subscribe("pro")
    assert (await user.call("GET", "/cycle")).status_code == 403
    await user.profile()
    today = (await user.call("GET", "/tracking/water/today")).json()["day"]
    cycle = {"last_period_start": today, "cycle_length_days": 28, "period_length_days": 5}
    assert (await user.call("PUT", "/cycle", json=cycle)).status_code == 200
    assert (await user.call("GET", "/cycle/insight")).json()["phase"] == "menstrual"


async def test_staff_events_push(app, user, client):
    await user.profile()
    await user.subscribe("plus")
    request_id = (await user.call("POST", "/requests", json=REQUEST)).json()["id"]
    for event in ({"event_id": "r1", "type": "request.answered", "data": {"request_id": request_id}},
                  {"event_id": "c1", "type": "chat.staff_message", "data": {"app_user_id": user.id, "message_id": 1}},
                  {"event_id": "s1", "type": "order.status",
                   "data": {"order_code": "FAKE-1", "delivery_state": "in_delivery"}}):
        assert (await client.post("/internal/v2/events", headers=WEBHOOK, json=event)).status_code == 200
    assert [t for _, t in app.state.pusher.sent] == ["تم تفعيل باقتك", "تم الرد عليك", "رسالة جديدة", "متابعة طلبك"]


@pytest.mark.parametrize("state,title_count", [
    ("in_delivery", 1), ("delivered", 1), ("pending_revision", 0), ("ready_to_print", 0),
    ("returned", 0), ("return_received", 0),
])
async def test_delivery_state_push(app, user, client, state, title_count):
    await user.profile()
    await user.subscribe("pro")
    app.state.pusher.sent.clear()
    r = await client.post("/internal/v2/events", headers=WEBHOOK, json={
        "event_id": state, "type": "order.status", "data": {"order_code": "FAKE-1", "delivery_state": state}})
    assert r.status_code == 200 and len(app.state.pusher.sent) == title_count


def test_delivery_push_texts():
    assert DELIVERY_PUSH == {"in_delivery": "طلبك خرج للتوصيل", "delivered": "طلبك وصل، بالهنا والشفا"}
