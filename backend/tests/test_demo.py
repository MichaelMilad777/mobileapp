import httpx
import pytest

import demo
from app import security


def test_refuses_mysql(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "mysql+asyncmy://u:p@127.0.0.1/crm")
    with pytest.raises(SystemExit):
        demo.database_url()


async def test_demo_login_and_pay(monkeypatch, tmp_path):
    monkeypatch.setattr(security, "new_otp", security.new_otp)  # restored after build_app patches it
    app, seed = demo.build_app(f"sqlite+aiosqlite:///{(tmp_path / 'd.db').as_posix()}", "http://demo")
    await seed()
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://demo") as http:
        phone = {"phone": "01012345678"}
        assert (await http.post("/api/v1/auth/otp/request", json=phone)).status_code == 204
        login = await http.post("/api/v1/auth/otp/verify", json={**phone, "code": "123456"})
        auth = {"Authorization": f"Bearer {login.json()['access_token']}"}
        assert (await http.get("/api/v1/foods", headers=auth)).json()
        profile = {"age": 30, "gender": "female", "weight_kg": 80, "height_cm": 165, "marital_status": "single",
                   "governorate_id": 1, "area_id": 101, "address": "شارع 1", "health_consent": True}
        assert (await http.put("/api/v1/me/profile", headers=auth, json=profile)).status_code == 200
        order = await http.post("/api/v1/subscriptions/checkout", headers=auth,
                                json={"tier": "pro", "payment_method": "instapay"})
        url = order.json()["payment_url"]
        assert (await http.get(url)).status_code == 200
        assert "✅" in (await http.post(url)).text
        assert (await http.get("/api/v1/me", headers=auth)).json()["tier"] == "pro"
        assert len((await http.get("/api/v1/plan/today", headers=auth)).json()["items"]) == 3
    await app.state.sessionmaker.kw["bind"].dispose()
