# XSPI Backend — Universal Multi-Game Anti-Cheat Platform

A commercially deployable, multi-tenant anti-cheat backend for game
developers and studios. One centralized platform serves many independent
customers, each with isolated workspaces containing their games, players,
sessions, security events, bans, and credentials.

**Stack:** Python 3.10+ · FastAPI · SQLAlchemy 2 · Alembic · Pydantic v2 ·
MySQL (production) / SQLite (dev & free-tier fallback) · Argon2id · JWT

## What's included

| Area | Highlights |
|---|---|
| **Developer accounts** | Registration, login, Argon2id hashing, rotating refresh tokens with reuse detection, email verification + password reset architecture, organizations, roles (owner / admin / developer / security_analyst / read_only), invitations |
| **Game registration** | Per-game public client id, server API keys (hashed, rotatable), server auth secret for signed proofs, version allow/block lists, integrations, per-game security configuration |
| **Authentication security** | Single-use hashed nonces with short TTL, replay protection, three pluggable identity providers (anonymous / server_signed / meta_quest), short-lived game JWTs with audience separation, refresh rotation, session revocation |
| **Runtime integrity** | Integrity reports with honest evidence tiers (client_report / platform_attestation / server_verified), server-side build + platform verification, integrity history |
| **Photon PUN 2** | Custom Authentication webhook implementing Photon's documented ResultCode contract, backend-issued short-lived credentials, ban/revocation enforcement, RPC volume monitoring |
| **Detection engine** | 12+ event types with severity/risk deltas, 0–100 risk scoring with 24h half-life decay, per-game configurable thresholds and per-event response rules: log → review → require re-auth → restrict → disconnect → temp ban |
| **Ban management** | Temporary/permanent bans, server-side enforcement at every auth gate, session revocation on ban, expiry, appeals workflow |
| **Dashboards** | Customer dashboard (`/dashboard`) and platform-owner dashboard (`/admin-dashboard`), both served by the app — no build tooling |
| **Licensing** | Editable plan tiers (Free / Developer / Studio / Enterprise), limits + feature entitlements enforced server-side, usage metering, grace periods, license keys with feature add-ons; payment-provider ready |
| **Operations** | Structured JSON logging, rate limiting, audit logs, lazy maintenance (no background workers required), Alembic migrations, 86 automated tests |

## Quick start (local)

```bash
cd xspi-backend
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

cp .env.example .env
# edit .env: set SECRET_KEY (python -c "import secrets; print(secrets.token_urlsafe(48))")
#           and BOOTSTRAP_ADMIN_EMAIL / BOOTSTRAP_ADMIN_PASSWORD

# SQLite by default (xspi.db) — switch DATABASE_URL for MySQL (see below)
alembic upgrade head

uvicorn app.main:app --reload
```

Then open:

- **API docs (OpenAPI):** http://localhost:8000/docs
- **Customer dashboard:** http://localhost:8000/dashboard
- **Platform admin dashboard:** http://localhost:8000/admin-dashboard
  (sign in with your `BOOTSTRAP_ADMIN_*` credentials)

### Running the tests

```bash
python -m pytest tests/ -q
```

86 tests cover developer accounts, tenant isolation, nonce/JWT/refresh
security, Photon integration, integrity evaluation, the risk engine and
automated responses, bans and appeals, licensing/quotas, and platform
administration.

## Using MySQL (production)

```bash
# 1. Create the database (PythonAnywhere: Databases tab, or your own server)
mysql -u USER -p -e "CREATE DATABASE xspi CHARACTER SET utf8mb4;"

# 2. Point the backend at it
export DATABASE_URL="mysql+pymysql://USER:PASSWORD@HOST:3306/xspi?charset=utf8mb4"

# 3. Migrate
alembic upgrade head
```

> **PythonAnywhere note (verified 2026-12):** free accounts created after
> 2026-01-15 (US) / 2026-01-08 (EU) no longer include MySQL. Those accounts
> can develop on SQLite (`sqlite:////home/USER/xspi.db`) and switch to MySQL
> when upgrading to a paid plan. The schema and queries are identical — only
> `DATABASE_URL` changes. Full details: [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md).

## The 5-minute customer journey

1. Register at `/dashboard` → an organization + Free subscription is created.
2. **Games → Register game** → public client id + server API key generated.
3. **Games → Credentials** → copy the server API key (shown once) into your
   game server's secret manager.
4. Import the [Unity SDK](../xspi-unity-sdk/README.md) and initialize it with
   the public client id + backend URL.
5. Watch security events, sessions and risk scores arrive; manage bans and
   appeals; upgrade the plan as the game grows (platform admin assigns plans
   from `/admin-dashboard`).

## Documentation

- [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md) — PythonAnywhere (verified
  limitations, ASGI beta + WSGI paths), MySQL, migrating to bigger hosts
- [docs/API.md](docs/API.md) — endpoint reference
- [docs/SECURITY.md](docs/SECURITY.md) — threat model, evidence tiers, and
  the honest limits of client-side anti-cheat
- [docs/LICENSING.md](docs/LICENSING.md) — plans, entitlements, usage
  metering, and where Stripe plugs in later

## Repository layout

```
xspi-backend/
├── app/
│   ├── main.py               # app factory, lifespan bootstrap, dashboards
│   ├── config.py             # env-driven settings
│   ├── database.py           # engine/session (MySQL + SQLite)
│   ├── models/               # 31 tables, tenant-chained
│   ├── schemas/              # Pydantic v2 (camelCase wire format)
│   ├── core/                 # security primitives, deps (tenant guards),
│   │                         # errors, rate limiting
│   ├── services/             # risk engine, auth providers, game auth,
│   │                         # bans, photon, licensing, audit, maintenance
│   ├── api/v1/endpoints/     # 11 routers, ~60 routes
│   └── static/               # dashboards (no build step)
├── alembic/                  # migrations
├── deployment/wsgi.py        # a2wsgi wrapper for PythonAnywhere WSGI
├── tests/                    # 86 tests
└── docs/
```

## Security principles

- Tenant isolation is enforced in the backend on every request; cross-tenant
  access returns 404 (no existence leaks).
- The Unity client never sees credentials: only the public client id.
- Passwords: Argon2id. Nonces, refresh tokens and API keys: hashed at rest.
- JWTs are audience-separated (dashboard / game / platform / photon); tokens
  for one surface are rejected on all others.
- Client-reported evidence can raise risk, never lower it, and can never
  trigger automatic permanent bans.
- Automatic permanent bans are disabled by default and, when enabled, are
  restricted to server-verified critical events.

Read [docs/SECURITY.md](docs/SECURITY.md) before selling — it states plainly
what this platform can and cannot guarantee.
