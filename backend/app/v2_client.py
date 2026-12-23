"""Server-to-server client for v2 (docs/v2-contract.md). Never log request bodies: they hold health data."""
import logging
from typing import Any, Protocol
from urllib.parse import quote

import httpx

log = logging.getLogger("app.v2")

# The connection was never made, so v2 cannot have seen the request: any call may move on.
NOT_SENT = (httpx.ConnectError, httpx.ConnectTimeout)
# This instance is restarting or unreachable behind its port: safe to ask another, if repeating is safe.
RETRY_STATUS = {502, 503}


class V2Error(Exception):
    def __init__(self, status_code: int | None, detail: str):
        super().__init__(f"v2 error {status_code}: {detail}")
        self.status_code = status_code
        self.detail = detail


class V2(Protocol):
    async def send_otp(self, normalized_phone: str, code: str) -> None: ...
    async def governorates(self) -> list[dict]: ...
    async def areas(self, governorate_id: int) -> list[dict]: ...
    async def link_customer(self, payload: dict) -> dict: ...
    async def create_app_order(self, payload: dict, *, idempotency_key: str) -> dict: ...
    async def get_order(self, order_code: str) -> dict: ...
    async def active_plan(self, cust_code: str, app_user_id: int) -> dict: ...
    async def crm_entitlement(self, app_user_id: int, normalized_phone: str) -> dict: ...
    async def close(self) -> None: ...


class V2Client:
    """Tries each v2 instance once, in order.

    A request that may have reached v2 is repeated elsewhere only when `repeatable` (a read, or a
    write carrying an idempotency_key). Otherwise only a failed connection moves on to the next URL.
    """

    def __init__(self, base_urls: str | list[str], token: str,
                 transport: httpx.AsyncBaseTransport | None = None):
        urls = [base_urls] if isinstance(base_urls, str) else base_urls
        self._bases = [url.rstrip("/") + "/app-link/v1" for url in urls]
        self._http = httpx.AsyncClient(
            headers={"Authorization": f"Bearer {token}"},
            timeout=httpx.Timeout(15.0, connect=3.0),
            trust_env=False,  # loopback call: a proxy would add X-Forwarded-For and be refused
            transport=transport,
        )

    async def _call(self, method: str, path: str, *, repeatable: bool | None = None, **kwargs: Any) -> Any:
        if repeatable is None:
            repeatable = method == "GET"
        for number, base in enumerate(self._bases, 1):
            last = number == len(self._bases)
            try:
                response = await self._http.request(method, base + path, **kwargs)
            except httpx.HTTPError as exc:
                if not last and (isinstance(exc, NOT_SENT)
                                 or repeatable and isinstance(exc, httpx.TransportError)):
                    log.warning("v2 instance %d failed (%s), trying the next", number, type(exc).__name__)
                    continue
                raise V2Error(None, type(exc).__name__) from exc
            if not last and repeatable and response.status_code in RETRY_STATUS:
                log.warning("v2 instance %d answered %d, trying the next", number, response.status_code)
                continue
            break
        if not response.is_success:
            raise V2Error(response.status_code, response.text[:300])
        if response.status_code == 204 or not response.content:
            return None
        try:
            return response.json()
        except ValueError as exc:
            raise V2Error(response.status_code, "invalid JSON") from exc

    async def send_otp(self, normalized_phone: str, code: str) -> None:
        await self._call("POST", "/otp/send", json={"normalized_phone": normalized_phone, "code": code})

    async def governorates(self) -> list[dict]:
        return await self._call("GET", "/lookups/governorates")

    async def areas(self, governorate_id: int) -> list[dict]:
        return await self._call("GET", "/lookups/areas", params={"governorate_id": governorate_id})

    async def link_customer(self, payload: dict) -> dict:
        return await self._call("POST", "/customers/link", json=payload)

    async def create_app_order(self, payload: dict, *, idempotency_key: str) -> dict:
        return await self._call("POST", "/orders", json={**payload, "idempotency_key": idempotency_key},
                                repeatable=True)

    async def get_order(self, order_code: str) -> dict:
        return await self._call("GET", f"/orders/{quote(order_code, safe='')}")

    async def active_plan(self, cust_code: str, app_user_id: int) -> dict:
        return await self._call("GET", f"/customers/{quote(cust_code, safe='')}/active-plan",
                                params={"app_user_id": app_user_id})

    async def crm_entitlement(self, app_user_id: int, normalized_phone: str) -> dict:
        # Safe to repeat: v2 only reads orders and stores the same customer link.
        return await self._call("POST", "/customers/crm-entitlement", repeatable=True,
                                json={"app_user_id": app_user_id, "normalized_phone": normalized_phone})

    async def close(self) -> None:
        await self._http.aclose()


class FakeV2Client:
    """In-memory stand-in for V2_FAKE=1 and tests."""

    def __init__(self) -> None:
        self.sent_otps: list[tuple[str, str]] = []
        self.links: list[dict] = []
        self.orders: list[dict] = []
        self._orders_by_key: dict[str, dict] = {}
        self.plan_items: list[dict] = [
            {"item_key": "demo-1", "product_name": "منتج تجريبي", "instructions": "قبل الأكل بنص ساعة",
             "dose": "1", "time_slots": ["08:00", "20:00"]},
        ]
        self.fail = False
        self.entitlement: dict = {"cust_code": None, "orders": [], "total": 0, "last_delivered_at": None}
        self.entitlement_calls: list[int] = []

    def _check(self) -> None:
        if self.fail:
            raise V2Error(None, "fake failure")

    async def send_otp(self, normalized_phone: str, code: str) -> None:
        self._check()
        self.sent_otps.append((normalized_phone, code))

    async def governorates(self) -> list[dict]:
        self._check()
        return [{"id": 1, "name": "القاهرة"}, {"id": 2, "name": "الجيزة"}]

    async def areas(self, governorate_id: int) -> list[dict]:
        self._check()
        return [{"id": governorate_id * 100 + 1, "name": "منطقة تجريبية"}]

    async def link_customer(self, payload: dict) -> dict:
        self._check()
        self.links.append(payload)
        return {"cust_code": f"APP{payload['app_user_id']}", "existed": False}

    async def create_app_order(self, payload: dict, *, idempotency_key: str) -> dict:
        self._check()
        if idempotency_key in self._orders_by_key:
            return self._orders_by_key[idempotency_key]
        self.orders.append({**payload, "idempotency_key": idempotency_key})
        code = f"FAKE-{len(self.orders)}"
        amount = {"pro": 1500, "plus": 3000, "vip": 5000}[payload["tier"]]
        self._orders_by_key[idempotency_key] = {
            "order_code": code, "amount": amount, "payment_url": f"https://pay.example.test/{code}",
            "needs_manual_items": False}
        return self._orders_by_key[idempotency_key]

    async def get_order(self, order_code: str) -> dict:
        self._check()
        return {"order_code": order_code, "paid": False, "paid_at": None, "delivery_state": None, "items": []}

    async def active_plan(self, cust_code: str, app_user_id: int) -> dict:
        self._check()
        return {"items": self.plan_items, "orders": []}

    async def crm_entitlement(self, app_user_id: int, normalized_phone: str) -> dict:
        self._check()
        self.entitlement_calls.append(app_user_id)
        return self.entitlement

    async def close(self) -> None:
        pass
