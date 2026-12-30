"""XSPI backend application factory.

Deployment on PythonAnywhere (verified 2026-12):
- ASGI (beta): `uvicorn --uds ${DOMAIN_SOCKET} app.main:app`
- WSGI (classic, all plans): deployment/wsgi.py wraps this app with a2wsgi.

Startup performs idempotent bootstrap: default plans, and (if configured via
env) the first platform admin account. No background workers are required;
all expiry handling is lazy plus an on-demand maintenance endpoint.
"""
from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from app.api.v1.router import api_router
from app.config import get_settings
from app.core.errors import register_exception_handlers
from app.database import SessionLocal
from app.logging_config import configure_logging

logger = logging.getLogger("xspi")

configure_logging()


def _bootstrap() -> None:
    from app.core import security
    from app.models import PlatformAdmin
    from app.services import licensing_service
    settings = get_settings()
    db = SessionLocal()
    try:
        licensing_service.ensure_default_plans(db)
        if settings.BOOTSTRAP_ADMIN_EMAIL and settings.BOOTSTRAP_ADMIN_PASSWORD:
            exists = db.query(PlatformAdmin).first()
            if exists is None:
                db.add(PlatformAdmin(
                    email=settings.BOOTSTRAP_ADMIN_EMAIL.lower(),
                    password_hash=security.hash_password(
                        settings.BOOTSTRAP_ADMIN_PASSWORD),
                    name=settings.BOOTSTRAP_ADMIN_NAME,
                    role="super_admin",
                ))
                db.commit()
                logger.info("bootstrap admin created (%s)",
                            settings.BOOTSTRAP_ADMIN_EMAIL)
    finally:
        db.close()
    logger.info("xspi backend started (env=%s, db=%s)",
                settings.ENV, settings.DATABASE_URL.split("://")[0])


def create_app() -> FastAPI:
    settings = get_settings()

    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        _bootstrap()
        yield

    app = FastAPI(
        title="XSPI Anti-Cheat Platform",
        description=(
            "Universal multi-game anti-cheat backend: authentication security, "
            "runtime integrity monitoring, Photon PUN 2 integration, risk "
            "scoring, ban management and licensing for game developers and "
            "studios."
        ),
        version=settings.APP_VERSION,
        docs_url="/docs",
        redoc_url="/redoc",
        lifespan=lifespan,
    )

    if settings.cors_origin_list:
        app.add_middleware(
            CORSMiddleware,
            allow_origins=settings.cors_origin_list,
            allow_credentials=True,
            allow_methods=["*"],
            allow_headers=["*"],
        )

    register_exception_handlers(app)
    app.include_router(api_router)

    # --- Dashboards (served by the app itself: works on the ASGI beta where
    # static file mappings are unavailable, and under WSGI alike) ---
    if settings.DASHBOARD_ENABLED:
        static_root = Path(__file__).parent / "static"
        dashboard_dir = static_root / "dashboard"
        admin_dir = static_root / "admin"
        if dashboard_dir.exists():
            app.mount("/dashboard",
                      StaticFiles(directory=str(dashboard_dir), html=True),
                      name="dashboard")
        if admin_dir.exists():
            app.mount("/admin-dashboard",
                      StaticFiles(directory=str(admin_dir), html=True),
                      name="admin-dashboard")

    @app.get("/", include_in_schema=False)
    def root() -> dict:
        return {
            "service": "XSPI Anti-Cheat Platform",
            "docs": "/docs",
            "dashboard": "/dashboard",
            "adminDashboard": "/admin-dashboard",
            "health": "/api/v1/health",
        }

    @app.get("/health", include_in_schema=False)
    def root_health() -> dict:
        from app.database import SessionLocal
        from app.models import Organization
        from sqlalchemy import select
        db = SessionLocal()
        try:
            db.execute(select(Organization.id).limit(1))
        finally:
            db.close()
        return {"status": "ok", "service": "xspi-backend",
                "version": get_settings().APP_VERSION}

    return app


app = create_app()
