"""Local demo of the app server: `python demo.py`. SQLite file + fake v2. NEVER run it in production.

- the OTP code is always 123456 (also printed in this window)
- paid plans open a local page with a "pay" button instead of a real gateway
"""
import logging
import os
import socket
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
DEMO_CODE = "123456"
WEBHOOK_TOKEN = "demo-webhook-token"


def database_url() -> str:
    """The demo's own SQLite file. Refuses to start next to a MySQL configuration."""
    env_file = HERE / ".env"
    configured = [value for key, value in os.environ.items() if key.upper() == "DATABASE_URL"]
    if env_file.exists():
        for line in env_file.read_text(encoding="utf-8-sig").splitlines():
            key, sep, value = line.strip().removeprefix("export ").partition("=")
            if sep and key.strip().upper() == "DATABASE_URL":
                configured.append(value.strip().strip("\"'"))
    for url in configured:
        if url and not url.lower().startswith("sqlite"):
            sys.exit("Demo mode refuses to start: DATABASE_URL (environment or .env) is not SQLite.\n"
                     "Run the demo from a copy without that setting.")
    return f"sqlite+aiosqlite:///{(HERE / 'demo.db').as_posix()}"


def lan_ip() -> str:
    """This machine's address on the local network, for a phone on the same Wi-Fi."""
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        try:
            s.connect(("10.255.255.255", 1))  # no packet is sent
            return s.getsockname()[0]
        except OSError:
            return "127.0.0.1"


def build_app(url: str, public_url: str):
    import httpx
    from fastapi.middleware.cors import CORSMiddleware
    from fastapi.responses import HTMLResponse
    from sqlalchemy import func, select

    from app import security
    from app.config import Settings
    from app.db import Base, make_engine
    from app.main import create_app
    from app.models import Food, MealAlternative
    from app.v2_client import FakeV2Client

    security.new_otp = lambda: DEMO_CODE  # demo process only

    class DemoV2Client(FakeV2Client):
        AREAS = {1: ["مدينة نصر", "المعادي", "مصر الجديدة"], 2: ["الدقي", "المهندسين", "6 أكتوبر"],
                 3: ["سموحة", "سيدي جابر"]}

        async def governorates(self):
            return [{"id": 1, "name": "القاهرة"}, {"id": 2, "name": "الجيزة"}, {"id": 3, "name": "الإسكندرية"}]

        async def areas(self, governorate_id):
            return [{"id": governorate_id * 100 + i, "name": name}
                    for i, name in enumerate(self.AREAS.get(governorate_id, []), 1)]

        async def create_app_order(self, payload, *, idempotency_key):
            order = await super().create_app_order(payload, idempotency_key=idempotency_key)
            # Unique across restarts (the fake's counter is in memory, the database is not).
            code = f"DEMO-{idempotency_key}"
            return {**order, "order_code": code, "payment_url": f"{public_url}/demo/pay/{code}"}

    v2 = DemoV2Client()
    v2.plan_items = [
        {"item_key": "morning", "product_name": "منتج تجريبي (صباحي)", "instructions": "قبل الفطار بنص ساعة مع كوباية مياه",
         "dose": "كيس واحد", "time_slots": ["08:00"]},
        {"item_key": "noon", "product_name": "منتج تجريبي (الغدا)", "instructions": "قبل الغدا بربع ساعة",
         "dose": "كبسولة", "time_slots": ["14:00"]},
        {"item_key": "night", "product_name": "أعشاب تجريبية", "instructions": "بعد العشا بساعة",
         "dose": "كوباية", "time_slots": ["21:00"]},
    ]
    settings = Settings(_env_file=None, database_url=url, jwt_secret="demo-only-secret-do-not-use-in-production",
                        v2_fake=True, otp_dev_echo=True, push_enabled=False, v2_webhook_token=WEBHOOK_TOKEN,
                        app_public_url=public_url, privacy_policy_url="", terms_url="")
    engine = make_engine(url)
    app = create_app(settings, engine=engine, v2=v2)
    # Lets the app's web preview call the demo from another port.
    app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])

    def page(body: str) -> HTMLResponse:
        return HTMLResponse(
            '<!DOCTYPE html><html lang="ar" dir="rtl"><meta charset="utf-8">'
            '<meta name="viewport" content="width=device-width, initial-scale=1">'
            '<body style="font-family:Tahoma,sans-serif;text-align:center;padding:48px 16px">' + body)

    @app.get("/demo/pay/{code}")
    async def pay_page(code: str):
        return page('<h2>دفع تجريبي</h2><p>مفيش فلوس حقيقية هنا.</p><form method="post">'
                    '<button style="font-size:20px;padding:14px 32px">ادفع (تجريبي)</button></form>')

    @app.post("/demo/pay/{code}")
    async def pay(code: str):
        # Same path a real payment takes: the v2 "order.paid" webhook.
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://demo") as http:
            response = await http.post(
                "/api/v1/internal/v2/events", headers={"Authorization": f"Bearer {WEBHOOK_TOKEN}"},
                json={"event_id": f"demo-paid-{code}", "type": "order.paid", "data": {"order_code": code}})
        if not response.is_success:
            return page("<h2>الطلب ده مش موجود.</h2>")
        return page("<h2>تم الدفع ✅</h2><p>ارجع للتطبيق.</p>")

    async def seed() -> None:
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        async with app.state.sessionmaker() as db:
            if not await db.scalar(select(func.count()).select_from(Food)):
                foods = [  # name, category, serving, grams, kcal, protein, carbs, fat, fiber
                    ("تفاح", "فواكه", "ثمرة متوسطة", 180, 94, 0.5, 25, 0.3, 4.4),
                    ("موز", "فواكه", "ثمرة متوسطة", 120, 107, 1.3, 27, 0.4, 3.1),
                    ("برتقال", "فواكه", "ثمرة متوسطة", 130, 62, 1.2, 15, 0.2, 3.1),
                    ("خيار", "خضار", "ثمرتين", 200, 30, 1.3, 7, 0.2, 1.0),
                    ("عيش بلدي", "نشويات", "رغيف", 90, 240, 8, 48, 1.5, 5),
                    ("أرز مطبوخ", "نشويات", "كوباية", 160, 208, 4.3, 45, 0.4, 0.6),
                    ("فول مدمس", "بروتين", "طبق صغير", 150, 165, 11, 28, 0.6, 8),
                    ("بيض مسلوق", "بروتين", "بيضة", 50, 78, 6.3, 0.6, 5.3, 0),
                    ("صدور فراخ مشوية", "بروتين", "قطعة", 120, 198, 37, 0, 4.3, 0),
                    ("زبادي", "ألبان", "علبة", 105, 64, 5.3, 7.4, 1.6, 0),
                ]
                keys = ("name_ar", "category", "serving_desc", "serving_grams", "calories", "protein_g",
                        "carbs_g", "fat_g", "fiber_g")
                db.add_all(Food(**dict(zip(keys, food))) for food in foods)
            if not await db.scalar(select(func.count()).select_from(MealAlternative)):
                meals = [("فطار", "فول بزيت خفيف + نص رغيف", "طبق صغير", 290),
                         ("فطار", "بيضتين مسلوقين + خيار", "طبق", 190),
                         ("غدا", "صدور فراخ مشوية + سلطة", "قطعة وطبق", 260),
                         ("غدا", "سمك مشوي + 4 معالق أرز", "سمكة متوسطة", 380),
                         ("عشا", "زبادي + تفاحة", "علبة وثمرة", 158),
                         ("عشا", "جبنة قريش + خضار", "4 معالق", 150)]
                db.add_all(MealAlternative(group_name_ar=g, item_name_ar=i, portion_desc=p, calories=c, sort_order=n)
                           for n, (g, i, p, c) in enumerate(meals))
            await db.commit()

    return app, seed


def main() -> None:
    import asyncio

    import uvicorn

    logging.basicConfig(level=logging.INFO)
    url = database_url()
    port = int(os.environ.get("DEMO_PORT", "8000"))
    public_url = os.environ.get("DEMO_PUBLIC_URL", f"http://{lan_ip()}:{port}").rstrip("/")
    app, seed = build_app(url, public_url)

    async def serve() -> None:
        await seed()
        print(f"\nDEMO MODE - local testing only. Login code: {DEMO_CODE}")
        print(f"Server: http://localhost:{port}   On your phone (same Wi-Fi): {public_url}")
        print(f"In app/.env set: EXPO_PUBLIC_API_URL={public_url}\n")
        await uvicorn.Server(uvicorn.Config(app, host="0.0.0.0", port=port)).serve()

    try:
        asyncio.run(serve())
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
