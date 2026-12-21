import json

import httpx
import pytest

from app.v2_client import V2Client, V2Error

from .conftest import WEBHOOK

EVENT = {"event_id": "x", "type": "something.new", "data": {}}


@pytest.mark.parametrize("headers,status", [
    ({}, 401),
    ({"Authorization": "Bearer wrong"}, 401),
    ({"Authorization": "test-webhook-token"}, 401),
    ({**WEBHOOK, "X-Forwarded-For": "1.2.3.4"}, 403),
    ({**WEBHOOK, "X-Forwarded-For": ""}, 403),
    (WEBHOOK, 200),
])
async def test_webhook_auth(client, headers, status):
    assert (await client.post("/internal/v2/events", headers=headers, json=EVENT)).status_code == status


async def test_empty_configured_token_refuses_all(app, client):
    app.state.settings.v2_webhook_token = ""
    r = await client.post("/internal/v2/events", headers={"Authorization": "Bearer "}, json=EVENT)
    assert r.status_code == 401


async def test_v2_client_requests():
    seen = []

    def handler(request):
        seen.append(request)
        if request.url.path.endswith("/otp/send"):
            return httpx.Response(204)
        if "active-plan" in request.url.path:
            return httpx.Response(200, json={"items": [], "orders": []})
        return httpx.Response(500, text="boom")

    v2 = V2Client("http://127.0.0.1:8000/", "svc", transport=httpx.MockTransport(handler))
    await v2.send_otp("01012345678", "123456")
    with pytest.raises(V2Error):
        await v2.create_app_order({"tier": "pro"}, idempotency_key="7")
    assert json.loads(seen.pop().content) == {"tier": "pro", "idempotency_key": "7"}
    await v2.active_plan("C 1", 5)
    with pytest.raises(V2Error):
        await v2.governorates()
    await v2.close()
    assert str(seen[0].url) == "http://127.0.0.1:8000/app-link/v1/otp/send"
    assert seen[0].headers["authorization"] == "Bearer svc"
    assert seen[1].url.raw_path == b"/app-link/v1/customers/C%201/active-plan?app_user_id=5"
