# Ginger app server

FastAPI service for the mobile app. Spec: `../docs/SPEC.md`, v2 contract: `../docs/v2-contract.md`.

## Local demo (Windows)

No MySQL, v2, WhatsApp or payment account needed. Install Python 3.13, then in Command Prompt:

```bat
cd backend
py -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python demo.py
```

Next time only `.venv\Scripts\activate` and `python demo.py`.

- Sign in with any Egyptian mobile number (e.g. `01012345678`); the code is always `123456`.
- Choosing a paid plan opens a test page with a pay button; no money is involved.
- The window prints the address to put in `app/.env` as `EXPO_PUBLIC_API_URL`, so a phone on the same
  Wi-Fi can reach the server (allow Python in the Windows Firewall prompt, private networks).
- Data is kept in `backend/demo.db`; delete the file to start over. `DEMO_PORT` and `DEMO_PUBLIC_URL`
  override the port (8000) and the printed address.
- The demo refuses to start if `DATABASE_URL` (environment or `.env`) is not SQLite. Anyone on your network
  can sign in while it runs, so use it for testing only.

## Run

Linux/macOS (on Windows use `.venv\Scripts\` instead of `.venv/bin/`):

```sh
cd backend
python -m venv .venv                    # Python 3.13
.venv/bin/pip install -r requirements.txt
cp ../deploy/.env.example .env          # then fill it in
.venv/bin/uvicorn app.asgi:app --host 127.0.0.1 --port 8101
```

Development without MySQL/v2: set `JWT_SECRET`, `V2_FAKE=1`, `OTP_DEV_ECHO=1` and
`DATABASE_URL=sqlite+aiosqlite:///./dev.db`, then create the tables once:

```sh
.venv/bin/python -c "import asyncio; from app.config import get_settings; from app.db import Base, make_engine; from app import models
async def main():
    async with make_engine(get_settings().database_url).begin() as c: await c.run_sync(Base.metadata.create_all)
asyncio.run(main())"
```

Tests: `.venv/bin/python -m pytest -q` (SQLite + fake v2; no `.env` needed).

Daily job (linked accounts' packages, renewal reminders, expiry): `.venv/bin/python -m app.jobs.run_daily`, once a day from cron /
Windows Task Scheduler, with `backend/` as the working directory (so `.env` is found).

CRM sync (new and unlinked accounts only): `.venv/bin/python -m app.jobs.sync_crm`, every 15 minutes,
same working directory.

Production (systemd + Apache on cPanel): `../deploy/DEPLOY.md`.

## Environment

| var | meaning |
|---|---|
| `DATABASE_URL` | `mysql+asyncmy://...` for the app-only DB user |
| `JWT_SECRET` | required, at least 32 characters |
| `V2_BASE_URLS` | v2 instances on loopback, comma-separated, tried in order (`V2_BASE_URL`, one URL, still works) |
| `V2_SERVICE_TOKEN` | app server → v2 |
| `V2_WEBHOOK_TOKEN` | v2 → app server; empty refuses every webhook |
| `PUBLIC_PAY_BASE_URL` | fallback only, for a relative `payment_url` from v2 (logs a warning) |
| `APP_PUBLIC_URL` | public origin of this server, e.g. `https://app.example.com` |
| `PRIVACY_POLICY_URL`, `TERMS_URL` | links shown in the app (`GET /api/v1/app-config`). Default: `<APP_PUBLIC_URL>/legal/privacy` and `<APP_PUBLIC_URL>/legal/terms` |
| `V2_FAKE` | `1` = in-memory fake v2 (development only) |
| `OTP_DEV_ECHO` | `1` = log the code instead of sending it (never in production) |
| `REVIEW_PHONE`, `REVIEW_OTP` | store reviewer login: this phone signs in with this 6-digit code and nothing is sent. Both empty = off (`../deploy/DEPLOY.md`, 7b) |
| `PUSH_ENABLED` | empty = real Expo pushes unless `V2_FAKE=1` |

## Database

MySQL 8.0+ or MariaDB 10.6+ (MySQL needs 8.0.13+ for the column defaults; tested on MariaDB 10.11
and MySQL 8.0.46). Apply as an admin, in order, before starting the server (all safe to re-run):
`mysql <db> < sql_migrations/001_init.sql`, then `mysql <db> < sql_migrations/002_account_deletion.sql`.
All `DATETIME` values are **UTC**; anything else writing to `app_*` tables (v2 screens) must write UTC
too, or omit the column and let the default fill it.

The app server should have its own database, with views in v2's database for the staff screens
(`../deploy/DEPLOY.md`, step 3).

To run the tests against a real server instead of SQLite, load both SQL files into an empty database
whose name contains `test` (its rows are deleted), then:

```sh
TEST_DATABASE_URL='mysql+asyncmy://user:pass@127.0.0.1:3306/ginger_test?charset=utf8mb4' .venv/bin/python -m pytest -q
```

(MySQL 8 without TLS also needs `&allow_public_key_retrieval=true`.)

## Deployment notes

- The reverse proxy must set `X-Forwarded-For` on public requests (and should not expose
  `/api/v1/internal/` at all). v2 calls that path directly on loopback.
- `/legal/privacy` and `/legal/terms` are public pages (files in `app/legal_pages/`): the proxy must
  expose them. Fill the `[...]` placeholders (company name, e-mail, address, refund policy) before release.
- OTP limits are per phone number. Add per-IP rate limiting at the proxy.

## Behaviour notes

- The current profile is the highest version. Saving only appends a row and clears `is_current` on the old one.
- Requests: one per rolling 7 days for Pro; Plus and VIP are unlimited (`app/tiers.py: REQUEST_LIMITS`).
- Checkout reuses an unpaid order (same tier and method) for 24 hours; its id is sent to v2 as `idempotency_key`.
- Account deletion (`DELETE /api/v1/me` with an `X-Delete-Token` header from `POST /auth/otp/verify`,
  `purpose=delete_account`) removes personal `app_*` rows and anonymizes `app_users`; subscriptions are kept.
- `/tracking/summary` takes the highest step count across sources.
