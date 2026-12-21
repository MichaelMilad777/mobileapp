# v2 changes for the customer app (design decisions)

Repo: MichaelMilad777/v2, branch `claude/app-link` (based on `feature/enterprise-analytics-redesign`).
Read with: SPEC.md and v2-contract.md in this folder. v2 rules: code/commits English, UI Arabic (Egyptian),
schema is owned by production: changes only via new idempotent files in `backend/sql_migrations/` (next number after 046), additive only, never ALTER/DELETE existing data.

## 1. Permissions (migration inserts rows into `permissions`, category `app`)
- `app_orders`: see/manage everything from the app (customers, orders, rules engine, chat, requests, follow-ups, profile history).
- `app_cal`: manage `app_foods` and `app_meal_alternatives`.

## 2. New tables (v2-owned)
- `app_customers(cust_code PK, app_user_id UNIQUE, is_app_only BOOL, created_at)`: link CRM customer ⇄ app user. `is_app_only=1` when v2 created the customer for the app.
- `app_order_meta(order_code PK, app_user_id, cust_code, tier, payment_method, idempotency_key UNIQUE, rules_version_id, explanation JSON, needs_manual_items BOOL, paid_at, cancelled_at, created_at)`.
- `app_product_instructions(product_id PK, instructions TEXT, dose VARCHAR, time_slots JSON, updated_at, updated_by)`.
- `app_package_base_items(id, tier, product_id, quantity)`.
- `app_rule_sets(id, version INT, is_active BOOL, created_at, created_by, note)` — publishing a change = new version row; previous stays for history. Rules belong to a rule set version.
- `app_rules(id, rule_set_id, tier NULL=all, priority INT, name, conditions JSON, actions JSON, is_active)`.
- `app_outbox_events(id, event_id UNIQUE, type, payload JSON, attempts, next_attempt_at, delivered_at, last_error)` for webhooks to the app server (retry with backoff from the existing Celery/beat or a small loop; follow whatever background mechanism v2 already uses).
(The `app_*` tables listed in SPEC §4 are created by the app server's migration; v2 only reads/writes them.)

## 3. Rules engine (pure function, `backend/app/services/app_rules_engine.py`)
Input: tier, profile snapshot (SPEC §4 profile JSON), derived values (bmi, renewal_number = count of previous paid app orders for this customer, last_weight_change_kg from latest follow-ups when available).
Start from `app_package_base_items` for the tier, then apply active rules of the active rule set (tier match or NULL) in ascending priority.
- conditions JSON: `{"all":[cond...]}` or `{"any":[cond...]}` (nestable). cond = `{"field", "op", "value"}`; fields: gender, age, bmi, weight_kg, height_cm, pregnant, breastfeeding, pregnancy_month, breastfeeding_months, marital_status, diseases (text), daily_medications (text), has_diseases, has_medications, renewal_number, last_weight_change_kg, governorate_id. ops: eq, ne, gt, gte, lt, lte, between, in, contains (case-insensitive Arabic-normalized: strip tashkeel, unify ا/أ/إ/آ, ى/ي, ة/ه), is_true, is_false.
- actions JSON list: `add {product_id, quantity}`, `remove {product_id}`, `replace {from_product_id, to_product_id}`, `set_quantity {product_id, quantity}`, `manual {reason}` (clears items, sets needs_manual_items, stops evaluation).
Output: items, needs_manual_items, explanation (list of fired rules with names + what each changed), rule_set_version.
Endpoint for staff preview: `POST /api/app-orders/rules/preview {tier, profile}` → output, without saving.

## 4. Visibility (the risky part — be exhaustive)
Central helper `backend/app/services/app_visibility.py`:
- `hide_app_customers(stmt, user)`: unless the user has `app_orders`, exclude customers whose cust_code is in `app_customers` with `is_app_only=1`.
- `hide_app_orders(stmt, user)`: unless `app_orders`, exclude orders present in `app_order_meta`, EXCEPT orders where the user is the assigned reviewer (`assigned_reviser_id`), who sees that order only.
Apply to EVERY place that lists, searches, counts, exports, reports, or resolves customers/orders: customers, orders, search, caller_id, export, reports*, dashboard*, owner_report, end_of_day, followup queue, problem_followups, customer_dues, links/resolve, whatsapp/facebook chat customer linking, sidebar_badges, notifications, watch, conversion_tracking exports (do not export app customers to ad audiences), any Celery tasks that iterate customers/orders. Grep for `Customer`/`Order` selects to find them all; list every file touched in the final report and every place deliberately left unfiltered with the reason. Direct fetch by id/code of a hidden record → 404 for users without access.
Tests: for each router family, a user without `app_orders` cannot see an app-only customer or an app order; a user with it can; the assigned reviewer sees only their order.

## 5. Server-to-server endpoints (`/app-link/v1/*`, per v2-contract.md)
Auth exactly like `require_uem` in `routers/uem_link.py` (refuse `X-Forwarded-For`, constant-time bearer compare) with new setting `APP_LINK_SERVICE_TOKEN`.
- `POST /orders` additionally accepts `idempotency_key` (string, the app subscription id): same key → return the existing order. Order creation: reuse v2's existing order-creation service (do not hand-write INSERTs that skip its logic); set `source='app'`, write `app_order_meta`; products from the engine; if `needs_manual_items`, create the order with no items and notify `app_orders` holders through v2's notification system with the customer profile attached.
- `payment_url` must be ABSOLUTE (setting `PUBLIC_BASE_URL`).
- `vodafone_cash` / `instapay`: reuse the existing payment-links service. It is currently disabled for the CRM; enable it ONLY for orders that have `app_order_meta` (keep the CRM-wide switch off). When accounting confirms → mark `app_order_meta.paid_at`, enqueue `order.paid`.
- `fawaterk`: new `backend/app/services/fawaterk.py` (create invoice → URL; webhook endpoint verifies Fawaterk's hash signature per their docs at https://fawaterk.com — read the official API docs; settings `FAWATERK_API_KEY`, `FAWATERK_PROVIDER_KEY`/vendor key as the docs require, base URL configurable for staging). On paid → same as above. If the docs cannot be reached, implement behind an interface with a clear TODO and tests using a fake, and report it.
- Unpaid app orders older than 72h: cancel via v2's normal cancel path, set `cancelled_at`, enqueue `order.cancelled {order_code}`.
- `delivery_state` changes on app orders enqueue `order.status`.
- `otp/send`: send WhatsApp authentication template named by setting `APP_OTP_TEMPLATE_NAME` (language `ar`) from the configured business number, using the existing WhatsApp sending service. Body carries only the code.
- `active-plan`: union of products of paid app orders whose `paid_at + 30 days` is in the future, joined with `app_product_instructions`.

## 6. Staff UI (React frontend, permission-gated, Arabic)
- "طلبات التطبيق" page (`app_orders`): list (tier tag with a distinct color, status, paid, needs manual items badge), detail: customer profile current + history with diff and "رجّع النسخة دي" (inserts a new `app_profile_versions` row, source `crm`, changed_by), follow-ups timeline, the order's rule explanation, and fill-items for manual orders.
- App order tag: everywhere an order chip/tag is rendered, app orders show "تطبيق · <tier>" in a distinct color.
- Rules screen (`app_orders`): base items per tier, rules list (priority drag or number), condition builder + action builder (no raw JSON for staff), product instructions editor, "تجربة" preview with a sample profile showing resulting items + explanation, publish → new rule set version.
- Requests inbox (`app_orders`): open requests, reply (sets status answered, enqueues `request.answered`), 24h SLA indicator.
- App chat screen (`app_orders`), separate from WhatsApp inbox: conversations list, messages, reply (enqueues `chat.staff_message`).
- Calories screens (`app_cal`): CRUD for `app_foods` and `app_meal_alternatives`.
All datetimes written to app_* tables in UTC.
