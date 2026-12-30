# XSPI — Commercial Multi-Game Anti-Cheat Platform

A universal anti-cheat platform you can sell to game developers and studios.
One centralized backend serves many independent customers with strictly
isolated workspaces, plus a reusable Unity C# SDK.

```
┌────────────────────┐        ┌─────────────────────┐
│  Unity Game (any)  │        │  Customer Browser   │
│  XSPI Unity SDK    │        │  /dashboard SPA     │
└─────────┬──────────┘        └──────────┬──────────┘
          │ HTTPS + JWT (game)           │ JWT (dashboard)
          ▼                              ▼
┌─────────────────────────────────────────────────────────┐
│                XSPI Backend (FastAPI)                    │
│  auth · games · game-auth · security · photon · bans ·  │
│  licensing · admin — multi-tenant, rate-limited,        │
│  audited, risk-scored, evidence-tiered                  │
└─────────────────────────────────────────────────────────┘
          ▲ Photon Cloud custom auth (webhook, inbound only)
```

## What's in this repository

| Path | Contents |
|---|---|
| [`xspi-backend/`](xspi-backend/README.md) | Complete Python backend: FastAPI + SQLAlchemy 2 + Alembic + MySQL/SQLite, multi-tenant architecture, developer accounts, game registration, nonce/JWT authentication, runtime integrity monitoring, Photon PUN 2 integration, risk engine with automated responses, ban management, customer dashboard, platform-owner dashboard, subscription/licensing architecture, 86 automated tests, deployment instructions |
| [`xspi-unity-sdk/`](xspi-unity-sdk/README.md) | Universal Unity C# SDK: `XSPIClient` facade, configuration ScriptableObject, three identity providers (server-signed / Meta Quest / anonymous), session + token lifecycle, heartbeat + RPC tracking, integrity reporting, ban handling, optional Photon PUN 2 module, examples |

## The product in one minute

A developer's journey from purchase to protected game:

1. **Sign up** at `/dashboard` → an isolated workspace (organization) with a
   Free subscription is created automatically.
2. **Register a game** → the platform generates a public client id, a server
   API key and a server signing secret, plus default security configuration
   and automated-response rules.
3. **Import the Unity SDK**, point its `AntiCheatConfig` at the backend,
   pick the identity provider matching their backend setup.
4. Their players authenticate through **single-use nonce challenges** with
   provider-verified identity proofs; sessions get short-lived JWTs and
   rotating refresh tokens.
5. The **risk engine** watches every signal — nonce misuse, token replay,
   unsupported builds, failed integrity reports, RPC flooding, ban evasion —
   and applies the customer's configured responses: require re-auth,
   restrict, disconnect, temporary ban. Permanent bans stay manual by
   default.
6. The studio's security team monitors events, sessions, players and
   devices from their dashboard, issues/lifts bans, reviews appeals, invites
   teammates with roles.
7. The **platform owner** (you) manages customers, plans, subscriptions,
   licenses and service-wide security from `/admin-dashboard`. Plans and
   limits are database rows — new tiers don't require code changes.

## Quick start

```bash
# Backend (Python 3.10+)
cd xspi-backend
pip install -r requirements.txt
cp .env.example .env       # set SECRET_KEY + BOOTSTRAP_ADMIN_*
alembic upgrade head
uvicorn app.main:app --reload
# → http://localhost:8000/docs · /dashboard · /admin-dashboard

# Tests
python -m pytest tests/ -q   # 86 passed
```

Unity side: copy `xspi-unity-sdk/XSPI` into your project — see the
[SDK README](xspi-unity-sdk/README.md).

## Hosting

Designed for PythonAnywhere (free tier works today) with a clean path to any
cloud host — including the **verified** 2026 free-tier facts (no MySQL on
new accounts, ASGI beta, whitelist-only outbound):
[xspi-backend/docs/DEPLOYMENT.md](xspi-backend/docs/DEPLOYMENT.md).

## Security & honesty

Anti-cheat is a domain full of overpromising. This platform separates
client-reported evidence, platform attestation, and server-verified
evidence, and never lets weak signals trigger permanent bans. Read
[xspi-backend/docs/SECURITY.md](xspi-backend/docs/SECURITY.md) — it is
written to be shown to customers.

## Scope

In: authentication security, session management, runtime integrity
monitoring, networking authentication (Photon PUN 2 first), RPC volume
monitoring, risk scoring, bans, licensing, multi-tenant dashboards.

Out (by design): movement validation, inventories, economies, matchmaking,
player progression — anything that isn't anti-cheat.

## License

Proprietary — all rights reserved. See [LICENSE](LICENSE). You are the
copyright holder; obtain proper legal review before selling subscriptions.
