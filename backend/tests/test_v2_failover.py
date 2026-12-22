"""V2Client with two v2 instances (rolling restarts)."""
import httpx
import pytest

from app.config import Settings
from app.v2_client import V2Client, V2Error

ONE, TWO = 8000, 8001
URLS = [f"http://127.0.0.1:{ONE}", f"http://127.0.0.1:{TWO}"]


def client(first, urls=URLS):
    """`first` is what instance 8000 does (exception or status); 8001 always works."""
    ports: list[int] = []

    def handler(request):
        ports.append(request.url.port)
        if request.url.port == ONE:
            if isinstance(first, int):
                return httpx.Response(first, text="down")
            raise first("down", request=request)
        if request.url.path.endswith("/otp/send"):
            return httpx.Response(204)
        return httpx.Response(200, json={"ok": True})

    return V2Client(urls, "svc", transport=httpx.MockTransport(handler)), ports


CALLS = {
    "read": lambda v2: v2.governorates(),
    "order": lambda v2: v2.create_app_order({"tier": "pro"}, idempotency_key="7"),
    "otp": lambda v2: v2.send_otp("01012345678", "123456"),
    "link": lambda v2: v2.link_customer({"app_user_id": 1}),
}
SAFE = ["read", "order"]
UNSAFE = ["otp", "link"]


@pytest.mark.parametrize("call", SAFE + UNSAFE)
@pytest.mark.parametrize("failure", [httpx.ConnectError, httpx.ConnectTimeout])
async def test_connection_never_made_moves_on(call, failure):
    v2, ports = client(failure)
    await CALLS[call](v2)
    assert ports == [ONE, TWO]


@pytest.mark.parametrize("call", SAFE)
@pytest.mark.parametrize("failure", [httpx.ReadTimeout, httpx.ReadError, httpx.RemoteProtocolError, 502, 503])
async def test_safe_calls_move_on(call, failure):
    v2, ports = client(failure)
    await CALLS[call](v2)
    assert ports == [ONE, TWO]


@pytest.mark.parametrize("call", UNSAFE)
@pytest.mark.parametrize("failure", [httpx.ReadTimeout, httpx.ReadError, httpx.RemoteProtocolError, 502, 503])
async def test_unsafe_calls_are_not_repeated_once_sent(call, failure):
    v2, ports = client(failure)
    with pytest.raises(V2Error):
        await CALLS[call](v2)
    assert ports == [ONE]


@pytest.mark.parametrize("status", [400, 404, 409, 500, 504])
async def test_other_statuses_are_final(status):
    v2, ports = client(status)
    with pytest.raises(V2Error) as error:
        await v2.governorates()
    assert ports == [ONE] and error.value.status_code == status


async def test_every_instance_down_is_tried_once():
    v2, ports = client(503, urls=[URLS[0], URLS[0]])
    with pytest.raises(V2Error) as error:
        await v2.governorates()
    assert ports == [ONE, ONE] and error.value.status_code == 503


@pytest.mark.parametrize("env,expected", [
    ({}, ["http://127.0.0.1:8000"]),
    ({"v2_base_url": "http://a:1/"}, ["http://a:1"]),
    ({"v2_base_url": "http://a:1", "v2_base_urls": " http://b:2/ , http://c:3,"}, ["http://b:2", "http://c:3"]),
    ({"v2_base_url": "http://a:1,http://b:2"}, ["http://a:1", "http://b:2"]),
    ({"v2_base_urls": " , "}, ["http://127.0.0.1:8000"]),
])
def test_url_settings(env, expected):
    assert Settings(_env_file=None, jwt_secret="x" * 40, **env).v2_urls == expected
