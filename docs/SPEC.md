# Ginger (customer app) — Technical Spec (v1)

Source of truth for product decisions: the plan doc "خطة تطبيق العملاء لأنظمة إنقاص الوزن".
Code, identifiers and commits are in English. All user-facing text is Egyptian Arabic, RTL.

## 1. Repo layout

```
mobileapp/
  backend/   FastAPI service ("app server")
  app/       Expo (React Native, TypeScript, expo-router) for Android + iOS
  docs/      this spec + v2-contract.md
```

## 2. Hard rules

1. The app server NEVER reads or writes CRM tables (Customers, Orders, Products, ...).
   It only touches tables prefixed `app_`, preferably in its own database that v2 reaches through views (`deploy/DEPLOY.md`), with a DB user that can reach nothing else.
2. Everything about CRM customers, orders, products, payment links and WhatsApp sending
   goes through v2's server-to-server endpoints (docs/v2-contract.md) via one `V2Client`.
3. Health data never leaves our servers. WhatsApp OTP messages carry only the code;
   payment gateway calls carry only amount/order/payer phone.
4. Profile data is versioned: never UPDATE a profile row in place; insert a new version.
5. Schema changes are additive SQL migration files (`backend/sql_migrations/NNN_name.sql`),
   idempotent (`CREATE TABLE IF NOT EXISTS`), MySQL 8.0+ or MariaDB 10.6+, utf8mb4.

## 3. Tiers

| tier | price EGP / month | adds |
|---|---|---|
| free | 0 | profile, Apple Health / Health Connect sync, meal alternatives, water + steps, weekly weight, calorie calculator, food calorie DB, ideal-weight calculator, daily-calorie-need calculator, upgrade offers |
| pro | 1500 | women: cycle vs water-retention tracking (asked on first use), daily plan & doses, weekly follow-up form, request/complaint/inquiry (Pro: max 1 per 7 days; Plus/VIP: unlimited; staff SLA 24h) |
| plus | 3000 | chat with support (separate staff screen in v2) |
| vip | 5000 | nothing extra in-app (bigger parcel) |

Each tier includes everything in the tiers above it. Paid tiers ship a physical parcel (CRM order).

**Package from company orders.** A user whose phone belongs to a CRM customer also gets a package from
that customer's normal CRM orders (not app orders) delivered in the last 30 days: their total (price minus
discount) of 1500+ → pro, 3000+ → plus, 5000+ → vip, until 30 days after the latest of those deliveries.
Checked at every login and at `GET /me` when the last check is over an hour old (5 minutes after a failed
one); if v2 cannot answer, the stored state stays. It is one `app_subscriptions` row per user with
`source='crm'` (`crm_order_code = crm-<user id>`), expired when the total drops below 1500. The effective
tier is still the highest active subscription, so it combines with app payments by the higher one.

## 4. Data model (app_* tables)

- `app_users`: id, phone (E.164-ish, unique), normalized_phone (digits, Egyptian local form `01XXXXXXXXX`), crm_cust_code (nullable; set after v2 link), created_at, last_login_at, is_blocked, crm_checked_at (nullable).
- `app_otp_codes`: id, normalized_phone, code_hash, expires_at, attempts, consumed_at, created_at. Code: 6 digits, 5 min TTL, max 5 attempts, max 3 sends / 15 min / phone.
- `app_refresh_tokens`: id, user_id, token_hash, expires_at (60 days), revoked_at, created_at. Access tokens: JWT HS256, 30 min.
- `app_profile_versions`: id, user_id, version (int, per user), data JSON, source ENUM('app','crm'), changed_by (nullable staff id), created_at, is_current BOOL. Revert = insert a new version copying an old one's data.
  Profile JSON fields: age, gender ('male'|'female'), weight_kg, height_cm, marital_status, pregnant (bool), pregnancy_month (1-9|null), breastfeeding (bool), breastfeeding_months (int|null), diseases (text), daily_medications (text), governorate_id, area_id, address (text), health_consent_at (ISO).
- `app_subscriptions`: id, user_id, tier, crm_order_code, status ENUM('awaiting_payment','active','expired','cancelled'), payment_method ENUM('vodafone_cash','instapay','fawaterk','crm'), source ENUM('app','crm') default 'app', payment_url, starts_at, ends_at, created_at. Each paid order opens its own 30 days. User's effective tier = highest tier among active subscriptions, else free.
- `app_weight_logs`: id, user_id, weight_kg, source ENUM('manual','health','followup'), logged_at.
- `app_water_logs`: id, user_id, day (DATE), ml.  (one row per add; sum per day)
- `app_step_logs`: id, user_id, day, steps, source; unique (user_id, day, source).
- `app_weekly_followups`: id, user_id, weight_kg, measurements_changed BOOL, measurements JSON (waist_cm, hips_cm, chest_cm, arm_cm, thigh_cm; all optional; the app sends only the toggle and leaves this null per owner), notes TEXT, created_at. Also writes an app_weight_logs row.
- `app_cycle_profiles`: user_id PK, last_period_start DATE, cycle_length_days INT, period_length_days INT, updated_at.
- `app_requests`: id, user_id, kind ENUM('request','complaint','inquiry'), body, status ENUM('open','answered','closed'), staff_reply, replied_by, replied_at, created_at. Limit applies to Pro only: 1 per rolling 7 days.
- `app_chat_messages`: id, user_id, sender ENUM('customer','staff'), staff_user_id, body, created_at, read_at. Plus/VIP only.
- `app_push_tokens`: id, user_id, expo_token unique, platform, created_at, last_seen_at.
- `app_notifications_sent`: id, user_id, kind, ref (e.g. subscription id + stage), sent_at; unique (user_id, kind, ref) to avoid duplicates.
- `app_foods` (managed by v2 `app_cal` screen, read-only for app server): id, name_ar, category, serving_desc, serving_grams, calories, protein_g, carbs_g, fat_g, fiber_g, is_active, updated_at.
- `app_meal_alternatives` (managed by v2 `app_cal`): id, group_name_ar (e.g. "فطار"), item_name_ar, portion_desc, calories, sort_order, is_active.
- `app_v2_events`: id, event_id unique, type, payload JSON, received_at (idempotency for v2 webhooks).

Tables used only by v2 (rules engine, product instructions, permissions) are created by v2, not here.

## 5. App server API (prefix `/api/v1`, JSON, Arabic error messages in `detail`)

Auth
- `POST /auth/otp/request {phone}` → 204. Calls V2 `send_otp`.
- `POST /auth/otp/verify {phone, code}` → `{access_token, refresh_token, user, is_new}`. With `purpose:"delete_account"` → `{delete_token, expires_in}` (10 min).
- `DELETE /me` + header `X-Delete-Token`: delete personal `app_*` rows, anonymize `app_users`, keep `app_subscriptions`. CRM untouched.
- `POST /auth/refresh {refresh_token}` → new pair (rotate; the replaced token still works for 1 minute, in case the reply was lost). `POST /auth/logout {refresh_token, expo_token?}`.

Me / profile
- `GET /me` → user, current profile, effective tier, `tier_source` (`app`, `crm` or null; a tie counts as `app`), active subscriptions (each with `source`), crm_linked.
- `PUT /me/profile {..profile fields}` → inserts new version. Requires health_consent on first save.
- `GET /me/profile/history` → versions (date + changed fields).
- `GET /lookups/governorates`, `GET /lookups/areas?governorate_id=` → proxied from V2 (cache 1h).

Tracking (free)
- `POST /tracking/weight`, `GET /tracking/weight?from&to`
- `POST /tracking/water {ml}`, `GET /tracking/water/today`
- `POST /tracking/steps/sync {days:[{day, steps}], source}` (from Health)
- `GET /tracking/summary` → today water/steps, last weight, weekly weight series, BMI.

Calculators (pure functions, also exposed so the app can show them) — `POST /calc/{bmi|ideal-weight|daily-calories|food-calories}`
- BMI = kg / m². Ideal weight range = BMI 18.5–24.9 at the user's height; also Devine formula point.
- Daily need: Mifflin-St Jeor BMR × activity factor (1.2, 1.375, 1.55, 1.725, 1.9; user picks in the calculator). Weight-loss target = need − 500 kcal, never below 1200 (women) / 1500 (men).
- If pregnant, breastfeeding, or diseases/daily_medications non-empty: still compute, and return `caution_note` (small-print text in Arabic: "الحساب ده استرشادي، ولحالتك يُفضَّل الرجوع لمختص قبل أي نظام.").
- food-calories: items [{food_id, grams}] → totals.

Content (free)
- `GET /foods?q&category`, `GET /meal-alternatives`.

Paid features (gated by effective tier; 403 with upgrade hint otherwise)
- `GET /plan/today` (pro+) → V2 `active_plan(cust_code)` merged; returns items with time slots + doses, and a per-day checklist state stored in `app_plan_checks` (user_id, day, item_key, checked_at) — add this table.
- `POST /plan/check {day, item_key, checked}`.
- `POST /followups` (pro+), `GET /followups`.
- `GET/PUT /cycle` (pro+, gender female only). `GET /cycle/insight` → phase + water-retention expectation text for today.
- `POST /requests` (pro+; Pro limited to 1/7 days), `GET /requests`.
- `GET /chat/messages?after_id`, `POST /chat/messages` (plus+).

Subscriptions
- `GET /tiers` → tiers, prices, features (static config). `GET /app-config` (public) → `{tiers, privacy_policy_url, terms_url}`.
- `POST /subscriptions/checkout {tier, payment_method}` → ensures CRM link (V2 `link_customer`), then V2 `create_app_order`; stores `awaiting_payment` subscription; returns `{subscription_id, payment_url}`.
- `GET /subscriptions` → list with status.

Push
- `POST /push/register {expo_token, platform}`.

Internal (from v2 only; bearer `V2_WEBHOOK_TOKEN`, reject if `X-Forwarded-For` present)
- `POST /internal/v2/events` with `{event_id, type, data}`:
  - `order.paid {order_code}` → subscription active, starts_at=now, ends_at=+30d, push "تم تفعيل باقتك".
  - `order.status {order_code, delivery_state}` → push on in_delivery/delivered.
  - `order.cancelled {order_code}` → subscription cancelled.
  - `request.answered {request_id}`, `chat.staff_message {user_id}` → push.
  Idempotent via `app_v2_events`.

Scheduler (APScheduler inside the service, or a CLI run by cron — pick CLI `python -m app.jobs.run_daily`):
- Renewal reminders per active subscription that is the user's latest: 7 days before end (push), 3 days before (push + set `pending_modal='renewal'` flag returned by GET /me once), last day (push), on expiry (status → expired; GET /me returns `pending_modal='expired'` once). Never more than these 4 touches; dedupe via app_notifications_sent.

## 6. App (Expo)

- expo-router, TypeScript, RTL forced (`I18nManager.forceRTL(true)`), Arabic font (Cairo via expo-font), calm design: white/soft green, large touch targets.
- Screens: Onboarding/OTP login → Profile wizard (with health consent + "البيانات دي مهمة جداً لتحديد الخدمة المناسبة" notice; women-only questions shown only if gender=female) → Home tabs:
  - الرئيسية: today water, steps, weight card, plan card (pro+) or upgrade card.
  - التتبع: weight log + chart, water, steps, weekly follow-up form (pro+).
  - الأدوات: calculators (BMI/ideal weight, daily calories, food calorie calculator), food DB search, meal alternatives.
  - حسابي: profile + history, subscription, requests (pro+), chat (plus+), cycle (pro+, women).
- Locked features show a lock + upgrade sheet listing tiers (from `GET /tiers`).
- Checkout: choose tier + method → open `payment_url` in browser (expo-web-browser) → poll `GET /me` on return.
- Health: `react-native-health` (iOS HealthKit) and `react-native-health-connect` (Android) for steps + weight read; requires a dev build (not Expo Go) — wire behind a `health` service with a no-op fallback.
- Push: expo-notifications; register token after login. Renewal/expiry modal driven by `pending_modal` from `/me`.
- API base URL from `app.config.ts` extra / `EXPO_PUBLIC_API_URL`.

## 7. Config (backend env)

`DATABASE_URL` (mysql+asyncmy, app-only user), `JWT_SECRET`, `V2_BASE_URLS` (or `V2_BASE_URL`), `V2_SERVICE_TOKEN`, `V2_WEBHOOK_TOKEN`, `APP_PUBLIC_URL` (public origin; `PRIVACY_POLICY_URL`/`TERMS_URL` default to `<APP_PUBLIC_URL>/legal/privacy` and `/legal/terms`, served by the app server), `V2_FAKE=1` (use in-memory fake V2Client for dev/tests), `OTP_DEV_ECHO=1` (log code instead of sending; never in prod).

## 8. Tests

pytest with SQLite (aiosqlite) for logic tests where SQL is portable, plus the fake V2Client. Must cover: OTP flow & limits, profile versioning/revert, tier gating, request weekly limit, calculators incl. caution note, checkout → webhook → active → expiry, reminder dedupe, internal webhook auth.
