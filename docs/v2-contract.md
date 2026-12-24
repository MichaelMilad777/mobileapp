# v2 ⇄ App server contract (server to server)

Base: `V2_BASE_URLS`, comma-separated instances tried in order, or the single `V2_BASE_URL` (v2 FastAPI, called on 127.0.0.1 like the UEM link; requests with `X-Forwarded-For` are refused).
Auth: `Authorization: Bearer <V2_SERVICE_TOKEN>`. JSON. Errors: `{detail}` with HTTP status.
Phones: send `normalized_phone` = Egyptian local form `01XXXXXXXXX`.

Failover: reads and `POST /orders` (which carries `idempotency_key`) move to the next instance on a connection error, timeout, 502 or 503. `POST /customers/crm-entitlement` (safe to repeat) moves on the same way. `POST /otp/send` and `POST /customers/link` move on only when the connection was never made.

## App server → v2 (prefix `/app-link/v1`)

| method + path | body | response |
|---|---|---|
| `POST /otp/send` | `{normalized_phone, code}` | `204`. v2 sends the approved WhatsApp authentication template with the code only. |
| `GET /lookups/governorates` | | `[{id, name}]` |
| `GET /lookups/areas?governorate_id=` | | `[{id, name}]` |
| `POST /customers/link` | `{app_user_id, normalized_phone, name?, governorate_id, area_id, address}` | `{cust_code, existed: bool}`. Existing CRM customer by phone → returns it unchanged. Otherwise v2 creates an app-only customer (hidden from everyone without `app_orders`). |
| `POST /customers/crm-entitlement` | `{app_user_id, normalized_phone}` | `{cust_code: int\|null, orders:[{order_code, amount, delivered_at}], total, last_delivered_at\|null}`. See "Company orders" below. |
| `POST /orders` | `{app_user_id, cust_code, tier, payment_method, profile_snapshot, idempotency_key}` | `{order_code, amount, payment_url, needs_manual_items: bool}`. v2 runs its rules engine on `profile_snapshot` + tier, creates the order tagged "app" + tier, awaiting payment, visible only to `app_orders`. Same `idempotency_key` (the app subscription id) → the existing order is returned. `payment_url` is absolute: v2 payment link (`.../pay/<token>`) for vodafone_cash/instapay, or Fawaterk invoice URL for `fawaterk`. |
| `GET /orders/{order_code}` | | `{order_code, paid: bool, paid_at, delivery_state, items:[{product_name, quantity}]}` |
| `GET /customers/{cust_code}/active-plan?app_user_id=` | | `{items:[{item_key, product_name, instructions, dose, time_slots:[\"08:00\", ...]}], orders:[{order_code, starts_at, ends_at}]}` — union of products of every paid app order whose 30 days are not over, and of the counted company orders (below), each for 30 days from its delivery (`starts_at` = delivery). Empty when `cust_code` is not the one linked to `app_user_id`. |

Fawaterk: v2 marks an order paid only after reading the invoice back (paid, EGP, at least the tier price), from the webhook or before the 72h cancel. The customer's browser returns to v2's `APP_PAYMENT_RETURN_URL` (`https://app.doaasohiel.com/pay/done?status=success|fail|pending`), a public page of the app server that only shows a message and links back with `ginger://`.

### Company orders (`crm-entitlement`, `active-plan`)

Counted: the customer's orders that are not app orders, not deleted or cancelled, in effective delivery
state `delivered` (not `partially_delivered`, returned, ...), delivered in the last 30 days, with
`Price - discount_amount > 0` (that value is `amount`; shipping is included as stored).
`delivered_at` (UTC, `...Z`) is when the order last entered "delivered" in `OrderStatusHistory`; without a
history row, `Orders.statuetime`, then `OrdDate` (CRM times are Cairo wall time).

Customer: the one already linked to `app_user_id` (`app_customers`). Otherwise v2 matches the phone on
`customer_phones` and `Customers.Tel1/Tel2`, skips customers linked to another live account, takes the one
who owns the most recent order of any kind (any state, also cancelled or returned; soft-deleted orders are
ignored; most recent by actual creation time, else `OrdDate`), or the only match even without orders, and
stores the link as `POST /customers/link` does. No match, or several with no order at all: `cust_code` is
null. No customer is created and no CRM table is written.

The app server calls this at login and `/me`, and also from two jobs: every 15 minutes for accounts not
linked yet (`python -m app.jobs.sync_crm`), so they are linked without the user opening the app, and once
a day for linked accounts (`python -m app.jobs.run_daily`) to recalculate their packages.

## v2 → App server

`POST {APP_SERVER_URL}/api/v1/internal/v2/events`, `Authorization: Bearer <V2_WEBHOOK_TOKEN>`, body `{event_id, type, data}`. Retries with the same `event_id` are safe.

| type | data |
|---|---|
| `order.paid` | `{order_code, paid_at}` |
| `order.status` | `{order_code, delivery_state}`: `pending_revision`, `ready_to_print`, `in_delivery`, `delivered`, `returned`, `return_received` (the customer is notified on `in_delivery` and `delivered`) |
| `order.cancelled` | `{order_code}` → the app subscription is marked cancelled |
| `request.answered` | `{request_id}` |
| `chat.staff_message` | `{app_user_id, message_id}` |

## Shared tables

v2's «مستخدمي التطبيق» screen (`GET /api/app-users`, permission `app_orders` or `app_orders_ops`) reads
`app_users` and `app_subscriptions` (`user_id, tier, status, source, starts_at, ends_at`) with v2's
`app_customers` and `Customers`. When the app tables are in their own database, v2 needs the
`app_subscriptions` view (v2 migration `049`, or `deploy/sql/v2_views.sql`). New app server columns
(migration `003`): `app_subscriptions.source` (`app` | `crm`), `payment_method` value `crm`,
`app_users.crm_checked_at` (app server only). The user page also reads `app_plan_checks` (view in v2
migration `050`).

v2 staff screens (permission `app_orders`, `app_cal`) read and write these `app_*` tables directly in the shared MySQL: `app_requests` (reply), `app_chat_messages` (staff messages), `app_weekly_followups`, `app_profile_versions` (view, diff, revert by inserting a new version with `source='crm'`), `app_foods`, `app_meal_alternatives`. The app server never touches CRM tables.

Deleted accounts: `app_users.is_deleted = 1`, phone columns hold placeholders and personal `app_*` rows are removed. Staff screens should treat such users as gone.
