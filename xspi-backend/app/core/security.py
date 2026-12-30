"""Core security primitives: password hashing, JWT, credential generation.

Rules enforced here:
- Passwords use Argon2id (argon2-cffi).
- Every random credential uses the cryptographically secure `secrets` module.
- Only hashes of nonces, refresh tokens and API keys are ever stored.
- JWTs are signed HS256 with the platform secret, always with issuer and
  audience validation. Four audiences exist: dashboard, game, platform, photon.
"""
from __future__ import annotations

import hashlib
import secrets
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, Optional

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError

from app.config import get_settings

_password_hasher = PasswordHasher()  # argon2id by default


def hash_password(password: str) -> str:
    return _password_hasher.hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    try:
        return _password_hasher.verify(password_hash, password)
    except VerifyMismatchError:
        return False
    except Exception:
        return False


def sha256_hex(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def _rand_urlsafe(nbytes: int) -> str:
    return secrets.token_urlsafe(nbytes)


# --- Credential generation (all secrets generated with `secrets`) ---

def generate_nonce() -> str:
    return "xnc_" + _rand_urlsafe(32)


def generate_refresh_token() -> str:
    return "xrt_" + _rand_urlsafe(48)


def generate_api_key() -> tuple[str, str, str]:
    """Return (full_key, key_id, full_key_hash). Full key shown once."""
    key_id = "k" + secrets.token_hex(6)
    secret = _rand_urlsafe(32)
    full_key = f"xgk_{key_id}.{secret}"
    return full_key, key_id, sha256_hex(full_key)


def generate_public_client_id() -> str:
    return "gpc_" + secrets.token_hex(10)


def generate_license_key() -> str:
    return "xlic_" + _rand_urlsafe(24)


def generate_invite_token() -> str:
    return "xin_" + _rand_urlsafe(32)


def generate_email_token() -> str:
    return "xet_" + _rand_urlsafe(32)


def generate_jti() -> str:
    return uuid.uuid4().hex


# --- JWT ---

JWT_ISSUER = "xspi"
AUD_DASHBOARD = "dashboard"
AUD_GAME = "game"
AUD_PLATFORM = "platform"
AUD_PHOTON = "photon"


class TokenError(Exception):
    """Raised when a JWT is invalid, expired, or has the wrong audience."""


def create_token(
    audience: str,
    subject: str,
    lifetime_minutes: int,
    extra_claims: Optional[Dict[str, Any]] = None,
) -> str:
    settings = get_settings()
    now = datetime.now(timezone.utc)
    claims: Dict[str, Any] = {
        "iss": JWT_ISSUER,
        "sub": subject,
        "aud": audience,
        "iat": now,
        "exp": now + timedelta(minutes=lifetime_minutes),
        "jti": generate_jti(),
    }
    if extra_claims:
        claims.update(extra_claims)
    return jwt.encode(claims, settings.SECRET_KEY, algorithm="HS256")


def decode_token(token: str, audience: str) -> Dict[str, Any]:
    settings = get_settings()
    try:
        return jwt.decode(
            token,
            settings.SECRET_KEY,
            algorithms=["HS256"],
            audience=audience,
            issuer=JWT_ISSUER,
        )
    except jwt.ExpiredSignatureError as exc:
        raise TokenError("token_expired") from exc
    except jwt.InvalidAudienceError as exc:
        raise TokenError("invalid_audience") from exc
    except jwt.InvalidIssuerError as exc:
        raise TokenError("invalid_issuer") from exc
    except jwt.InvalidSignatureError as exc:
        raise TokenError("invalid_signature") from exc
    except jwt.PyJWTError as exc:
        raise TokenError("invalid_token") from exc
