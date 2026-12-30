"""Email delivery architecture.

The first working version ships a ConsoleEmailAdapter that logs message
content (verification / reset links) so the flows are testable without a
mail provider. Swap to SmtpEmailAdapter by setting XSPI_EMAIL_ADAPTER=smtp
plus SMTP_* variables — no code changes elsewhere.
"""

from __future__ import annotations

import logging
import smtplib
from email.message import EmailMessage
from typing import Protocol

from app.core.config import settings

logger = logging.getLogger("xspi.email")


class EmailAdapter(Protocol):
    def send(self, *, to: str, subject: str, body: str) -> None: ...


class ConsoleEmailAdapter:
    """Logs emails — used in development/testing and on hosts without SMTP."""

    def send(self, *, to: str, subject: str, body: str) -> None:
        logger.info("EMAIL to=%s subject=%r body=%s", to, subject, body.replace("\n", " | "))


class SmtpEmailAdapter:
    """Real delivery via SMTP; requires credentials from the environment."""

    def send(self, *, to: str, subject: str, body: str) -> None:
        message = EmailMessage()
        message["From"] = settings.smtp_from
        message["To"] = to
        message["Subject"] = subject
        message.set_content(body)
        with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=10) as server:
            server.starttls()
            if settings.smtp_username:
                server.login(settings.smtp_username, settings.smtp_password)
            server.send_message(message)


class NoneEmailAdapter:
    """Disables outbound email entirely (e.g. air-gapped installs)."""

    def send(self, *, to: str, subject: str, body: str) -> None:  # noqa: D401
        return


def get_email_adapter() -> EmailAdapter:
    mapping = {
        "console": ConsoleEmailAdapter,
        "smtp": SmtpEmailAdapter,
        "none": NoneEmailAdapter,
    }
    cls = mapping.get(settings.email_adapter, ConsoleEmailAdapter)
    return cls()
