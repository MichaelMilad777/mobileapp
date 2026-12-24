# Deploying the Ginger app server on cPanel/WHM

Everything runs as `root` on the server unless a step says otherwise. Replace `<domain>`, `<cpuser>`
(the cPanel account that owns the domain) and `<v2db>` (v2's database name).

```
phone app ── HTTPS ──> Apache (app.doaasohiel.com) ──> 127.0.0.1:8101  Ginger (systemd)
                                                      │        ▲
                             v2 on 127.0.0.1:8000/8001 <────────┘  (webhooks, direct on loopback)
```

## 0. Before you start

- **v2 must already have the app link**: the `/app-link/v1` routes (`backend/app/routers/app_link.py`,
  migrations `047`/`048`). Without them nobody can sign in, because v2 sends the OTP.
- **Port.** 8101 (8100 is already used on the production server). Check: `ss -ltnp | grep ':8101 '`.
  If anything is listed, pick a free port and use it in `GINGER_PORT`, the Apache include,
  v2's `APP_SERVER_URL` and the commands below.
- **Versions.** `mysql --version` (MariaDB 10.6+ or MySQL 8.0+) and `python3.13 --version`.
  If Python 3.13 is missing, install it next to the system Python (distribution package, or
  [`uv python install 3.13`](https://docs.astral.sh/uv/) into a world-readable folder such as
  `UV_PYTHON_INSTALL_DIR=/opt/ginger/python`, not under `/root`). Do not replace the system Python.
- **Binary log.** The server uses `READ COMMITTED`. If `SHOW VARIABLES LIKE 'log_bin'` is `ON`,
  `binlog_format` must be `MIXED` or `ROW`, not `STATEMENT`, or every write fails.

## 1. Subdomain and certificate

1. cPanel (account `<cpuser>`) → **Domains** → create `app.doaasohiel.com`. Point its DNS `A` record at
   the server if the zone is hosted elsewhere.
2. WHM → **Manage AutoSSL** → run AutoSSL for `<cpuser>`. Wait until `https://app.doaasohiel.com` has a
   valid certificate.
3. cPanel → **Domains** → turn on **Force HTTPS Redirect** for it.

## 2. User and code

The code lives outside v2 and outside `public_html`, owned by root and only readable by the service.

```sh
useradd --system --home-dir /opt/ginger --shell /sbin/nologin ginger
mkdir -p /opt/ginger/releases /etc/ginger
```

On your computer, in the repository (only committed files are packed, so no `.env` or database):

```sh
git archive --format=tar.gz -o ginger.tar.gz HEAD backend deploy
scp ginger.tar.gz root@SERVER:/root/
```

On the server:

```sh
REL=/opt/ginger/releases/$(date +%Y%m%d-%H%M%S)
mkdir -p $REL && tar -xzf /root/ginger.tar.gz -C $REL
python3.13 -m venv $REL/venv
$REL/venv/bin/pip install -r $REL/backend/requirements.txt
$REL/venv/bin/pip freeze > $REL/installed.txt
chmod -R u=rwX,go=rX /opt/ginger
ln -sfn $REL /opt/ginger/current
```

## 3. Database

The app server gets **its own database**. It only touches `app_*` tables, and its user can reach
nothing in the CRM.

```sh
mysql <<'SQL'
CREATE DATABASE ginger CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
CREATE USER 'ginger'@'127.0.0.1' IDENTIFIED BY 'A-LONG-RANDOM-PASSWORD';
GRANT SELECT, INSERT, UPDATE, DELETE ON ginger.* TO 'ginger'@'127.0.0.1';
SQL
cd /opt/ginger/current/backend
mysql ginger < sql_migrations/001_init.sql
mysql ginger < sql_migrations/002_account_deletion.sql
mysql ginger < sql_migrations/003_crm_entitlement.sql
```

All are safe to run again.

**Connect v2 to these tables.** v2's staff screens (requests, chat, follow-ups, profiles, foods) read
and write them by name in v2's own database, so add views there:

```sh
# must return nothing; a real table here means app tables were loaded into v2's database before
mysql -N <v2db> -e "SHOW FULL TABLES WHERE Table_type='BASE TABLE'" \
  | grep -E '^app_(users|profile_versions|weekly_followups|requests|chat_messages|foods|meal_alternatives)\b'
sed 's/__V2_DB__/<v2db>/g; s/__APP_DB__/ginger/g' /opt/ginger/current/deploy/sql/v2_views.sql | mysql
```

v2's database user needs its usual rights on `<v2db>.*`, which cover the views. If it only has
table-by-table grants, grant it `SELECT, INSERT, UPDATE, DELETE` on these eight views.

Backups: a database created from the shell does not belong to any cPanel account, so account backups
skip it. Add `mysqldump --single-transaction ginger` to the server's backups.

<details>
<summary>Alternative: keep the tables inside v2's database (no views)</summary>

Run the two SQL files against `<v2db>`, do not run `v2_views.sql`, point `DATABASE_URL` at `<v2db>`
and grant table by table (MySQL/MariaDB cannot grant on `app_%`). Grant only the tables created by
`001_init.sql`, not v2's own `app_customers`, `app_order_meta`, `app_rules` and so on:

```sh
for t in $(grep -oP 'CREATE TABLE IF NOT EXISTS \Kapp_\w+' sql_migrations/001_init.sql); do
  echo "GRANT SELECT, INSERT, UPDATE, DELETE ON \`<v2db>\`.\`$t\` TO 'ginger'@'127.0.0.1';"
done | mysql
```
</details>

## 4. Settings

```sh
cp /opt/ginger/current/deploy/.env.example /etc/ginger/ginger.env
chmod 600 /etc/ginger/ginger.env      # root only; systemd reads it before dropping to "ginger"
nano /etc/ginger/ginger.env
```

Set at least `DATABASE_URL`, `JWT_SECRET`, `V2_BASE_URLS`, `V2_SERVICE_TOKEN`, `V2_WEBHOOK_TOKEN`,
`APP_PUBLIC_URL`. Keep `V2_FAKE=0` and `OTP_DEV_ECHO=0`.

In **v2's** `.env`, set the other side and restart v2 the way you normally do:

```
APP_LINK_SERVICE_TOKEN=<same as V2_SERVICE_TOKEN>
V2_WEBHOOK_TOKEN=<same as V2_WEBHOOK_TOKEN>
APP_SERVER_URL=http://127.0.0.1:8101
PUBLIC_BASE_URL=<public CRM address, used in payment links>
APP_OTP_TEMPLATE_NAME=<approved WhatsApp authentication template>
APP_OTP_TEMPLATE_LANGUAGE=<language of that template as approved by Meta, e.g. ar_EG>
```

For online payment (Fawaterk), also in v2's `.env`:

```
FAWATERK_API_KEY=<dashboard API key; it also signs the webhook>
FAWATERK_BASE_URL=https://app.fawaterk.com
APP_PAYMENT_RETURN_URL=https://app.doaasohiel.com/pay/done
```

Leave `FAWATERK_VENDOR_KEY` unset. `PUBLIC_BASE_URL` must be reachable by Fawaterk: v2 sends
`<PUBLIC_BASE_URL>/webhooks/fawaterk_json` with each invoice. `/pay/done` is served by this app
server and only shows a message; v2 confirms the payment itself.

`APP_SERVER_URL` must be the loopback address: webhooks sent through Apache are refused.

Fill the `[...]` placeholders in `backend/app/legal_pages/` (company, e-mail, address, refund policy)
before real users see them.

## 5. Service

```sh
cp /opt/ginger/current/deploy/ginger.service /opt/ginger/current/deploy/ginger-daily.service \
   /opt/ginger/current/deploy/ginger-daily.timer /opt/ginger/current/deploy/ginger-crm-sync.service \
   /opt/ginger/current/deploy/ginger-crm-sync.timer /etc/systemd/system/
systemctl daemon-reload
systemctl enable --now ginger ginger-daily.timer ginger-crm-sync.timer
systemctl status ginger --no-pager
```

`ginger-daily` runs every morning: it recalculates the company-order packages of linked accounts, then
reminders and expiry. `ginger-crm-sync` runs every 15 minutes, for new and unlinked accounts only: it
links them to their CRM customer by phone and gives them their package without the user opening the app
(its first run is also the backfill). Both stop checking early when v2 does not answer. On a server set
up before this job existed, repeat the `cp` and `systemctl` lines above.

## 6. Apache

```sh
D=/etc/apache2/conf.d/userdata/ssl/2_4/<cpuser>/app.doaasohiel.com
mkdir -p $D && cp /opt/ginger/current/deploy/apache-ginger.conf $D/ginger.conf
/scripts/ensure_vhost_includes --user=<cpuser>
apachectl configtest && /scripts/restartsrvc_httpd
```

If `configtest` rejects `ProxyPass` or `RequestHeader`, add `mod_proxy`, `mod_proxy_http` and
`mod_headers` in WHM → **EasyApache 4**. If the server runs cPanel's NGINX reverse proxy, it sits in
front of Apache and this include still applies.

Sign-in codes are limited per phone number only; add per-IP rate limiting (ModSecurity or similar).

## 7. Health check

```sh
curl -fsS http://127.0.0.1:8101/api/v1/app-config                      # process is up
curl -s -o /dev/null -w '%{http_code}\n' -H 'Content-Type: application/json' \
  -d '{"refresh_token":"x"}' http://127.0.0.1:8101/api/v1/auth/refresh  # 401 = database reachable
curl -fsS https://app.doaasohiel.com/api/v1/app-config                     # through Apache
curl -s -o /dev/null -w '%{http_code}\n' -X POST \
  https://app.doaasohiel.com/api/v1/internal/v2/events                     # must be 403
```

Then sign in from the app with your own number: the code must arrive on WhatsApp (this proves the v2
link), and a test request sent from the app must show up in v2.

Set `EXPO_PUBLIC_API_URL=https://app.doaasohiel.com` in `app/.env` for the mobile build.

## 7b. App store reviewer login (only while the app is in review)

Apple and Google reviewers cannot receive the WhatsApp code. One dedicated phone can sign in with a
fixed code; v2 is not asked to send anything for it.

1. Make the number: 019 and 8 random digits, e.g. from
   `python3 -c "import secrets;print(f'019{secrets.randbelow(10**8):08d}')"`. No operator uses 019, so it
   cannot belong to a person; the server refuses a real number here.
2. Make a code: `python3 -c "import secrets;print(f'{secrets.randbelow(10**6):06d}')"`
3. Add `REVIEW_PHONE=` and `REVIEW_OTP=` to `/etc/ginger/ginger.env`, then `systemctl restart ginger`.
4. Sign in once from the app with them, fill the profile with made-up data, and give the account a
   paid plan so the reviewer can see every screen (no payment, no CRM order). Run in `mysql ginger`,
   with your number:

```sql
INSERT INTO app_subscriptions (user_id, tier, crm_order_code, status, payment_method, payment_url, starts_at, ends_at)
SELECT id, 'vip', CONCAT('REVIEW-', id, '-', UNIX_TIMESTAMP()), 'active', 'instapay', '',
       UTC_TIMESTAMP(6), UTC_TIMESTAMP(6) + INTERVAL 180 DAY
FROM app_users WHERE normalized_phone = '01XXXXXXXXX';
```

Every use is logged (`journalctl -u ginger | grep "store review"`). Sends and wrong attempts are
limited like any phone. The number must never hold real customer data. To switch it off, empty both
values and restart. A reviewer who tries "delete account" removes it: repeat step 4.

## 8. Logs

```sh
journalctl -u ginger -f                 # live
journalctl -u ginger --since "1 hour ago"
journalctl -u ginger-daily -n 50
systemctl list-timers ginger-daily.timer ginger-crm-sync.timer
journalctl -u ginger-crm-sync -n 50
tail -f /var/log/apache2/error_log
```

`v2 instance 1 failed (...)` means a request moved to the next v2 instance; it is expected during a
rolling restart. `v2 call failed` means none could serve it.

## 9. Update and rollback

**Company-order packages and the app users screen** (this order matters):

1. App server: `mysql ginger < sql_migrations/003_crm_entitlement.sql` (the running old code keeps working).
2. v2's database, as the database admin: `mysql <v2db> < v2/backend/sql_migrations/049_app_subscriptions_view.sql`.
   It creates the `app_subscriptions` view over `ginger` and does nothing if the view exists or `ginger`
   is named differently (then use `v2_views.sql`). Check: `mysql <v2db> -e 'SELECT source FROM app_subscriptions LIMIT 1'`.
   Also run `v2_views.sql` again so that the `app_users` view picks up the new column (optional for v2).
   If v2's database user has table-by-table grants, grant it `SELECT` on the new view.
3. Deploy and restart v2 (new endpoint and screen), then the app server. An app server that is newer than
   v2 only logs `CRM orders check failed` and changes nothing.

Update: repeat "User and code" from `git archive` on (skip `useradd`), run any new SQL files (then
`v2_views.sql` again if columns changed), `systemctl restart ginger`, and run the health check. The
restart interrupts the service for a few seconds.

Rollback: point `current` at the previous release, which still has its own virtualenv.

```sh
ls -1 /opt/ginger/releases
ln -sfn /opt/ginger/releases/<previous> /opt/ginger/current
systemctl restart ginger
```

When rolling back to a release without `app/jobs/sync_crm.py`, also run
`systemctl disable --now ginger-crm-sync.timer`.

Migrations only add tables and columns, so older code keeps working with the newer database. One exception: code from
before company-order packages cannot read an active row with `payment_method='crm'`, so when rolling
back past it, first run
`mysql ginger -e "UPDATE app_subscriptions SET status='expired' WHERE source='crm'"`
(the next release restores them at the next check).

To take the app server offline entirely: `systemctl disable --now ginger ginger-daily.timer ginger-crm-sync.timer`, remove
the Apache include, then `/scripts/rebuildhttpdconf && /scripts/restartsrvc_httpd`. v2 is unaffected
(undelivered webhooks stay in its outbox).
