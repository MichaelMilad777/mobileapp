"""Server-to-server client for v2 (docs/v2-contract.md). Never log request bodies: they hold health data."""
from typing import Any, Protocol
from urllib.parse import quote

import httpx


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
    async def close(self) -> None: ...


class V2Client:
    def __init__(self, base_url: str, token: str, transport: httpx.AsyncBaseTransport | None = None):
        self._http = httpx.AsyncClient(
            base_url=base_url.rstrip("/") + "/app-link/v1",
            headers={"Authorization": f"Bearer {token}"},
            timeout=15.0,
            trust_env=False,  # loopback call: a proxy would add X-Forwarded-For and be refused
            transport=transport,
        )

    async def _call(self, method: str, path: str, **kwargs: Any) -> Any:
        try:
            response = await self._http.request(method, path, **kwargs)
        except httpx.HTTPError as exc:
            raise V2Error(None, type(exc).__name__) from exc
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
        return await self._call("POST", "/orders", json={**payload, "idempotency_key": idempotency_key})

    async def get_order(self, order_code: str) -> dict:
        return await self._call("GET", f"/orders/{quote(order_code, safe='')}")

    async def active_plan(self, cust_code: str, app_user_id: int) -> dict:
        return await self._call("GET", f"/customers/{quote(cust_code, safe='')}/active-plan",
                                params={"app_user_id": app_user_id})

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

    async def close(self) -> None:
        pass
