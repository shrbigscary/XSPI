"""Enumerations shared across models, schemas and services."""

from __future__ import annotations

from enum import Enum


class StrEnum(str, Enum):
    def __str__(self) -> str:  # pragma: no cover
        return self.value


# --- Organizations / developer accounts --------------------------------------

class OrgRole(StrEnum):
    OWNER = "owner"
    ADMINISTRATOR = "administrator"
    DEVELOPER = "developer"
    SECURITY_ANALYST = "security_analyst"
    READ_ONLY = "read_only"


class UserStatus(StrEnum):
    ACTIVE = "active"
    SUSPENDED = "suspended"


class MemberStatus(StrEnum):
    ACTIVE = "active"
    SUSPENDED = "suspended"
    REMOVED = "removed"


class InvitationStatus(StrEnum):
    PENDING = "pending"
    ACCEPTED = "accepted"
    REVOKED = "revoked"
    EXPIRED = "expired"


# --- Games ---------------------------------------------------------------------

class GameStatus(StrEnum):
    ACTIVE = "active"
    DISABLED = "disabled"
    DELETED = "deleted"


class VersionStatus(StrEnum):
    SUPPORTED = "supported"
    DEPRECATED = "deprecated"
    BLOCKED = "blocked"


class ApiKeyScope(StrEnum):
    SERVER = "server"  # server-to-server only; never shipped in game clients


class IntegrationKind(StrEnum):
    IDENTITY = "identity"      # authenticates players
    NETWORKING = "networking"  # e.g. Photon custom authentication


class IntegrationProvider(StrEnum):
    DEVICE = "device"          # default: client-supplied device identity
    META_QUEST = "meta_quest"  # verified server-side via graph.oculus.com
    PHOTON = "photon"
    CUSTOM = "custom"


# --- Game authentication / sessions --------------------------------------------

class ChallengeStatus(StrEnum):
    PENDING = "pending"
    CONSUMED = "consumed"
    EXPIRED = "expired"


class PlayerStatus(StrEnum):
    ACTIVE = "active"
    FLAGGED = "flagged"
    BANNED = "banned"


class SessionState(StrEnum):
    ACTIVE = "active"
    RESTRICTED = "restricted"      # keep-alive but flagged for review
    REQUIRES_REAUTH = "requires_reauth"
    REVOKED = "revoked"
    EXPIRED = "expired"
    CLOSED = "closed"


class RefreshOwnerType(StrEnum):
    USER = "user"                  # dashboard developer
    GAME_SESSION = "game_session"  # in-game player session


# --- Security -------------------------------------------------------------------

class SecurityEventType(StrEnum):
    # Authentication-layer
    NONCE_INVALID = "nonce_invalid"
    NONCE_REUSED = "nonce_reused"
    NONCE_EXPIRED = "nonce_expired"
    CHALLENGE_ABUSE = "challenge_abuse"
    TOKEN_EXPIRED = "token_expired"
    JWT_SIGNATURE_INVALID = "jwt_signature_invalid"
    REFRESH_TOKEN_REUSED = "refresh_token_reused"
    AUTH_PROVIDER_REJECTED = "auth_provider_rejected"
    AUTH_PROVIDER_UNREACHABLE = "auth_provider_unreachable"
    REPEATED_AUTH_FAILURES = "repeated_auth_failures"
    UNEXPECTED_GAME_ID = "unexpected_game_id"
    # Game/build
    UNSUPPORTED_GAME_VERSION = "unsupported_game_version"
    INTEGRITY_CHECK_FAILED = "integrity_check_failed"
    INTEGRITY_SUSPICIOUS = "integrity_suspicious"
    INTEGRITY_ATTESTED = "integrity_attested"
    UNSUPPORTED_BUILD = "unsupported_build"
    # Networking
    PHOTON_AUTH_INVALID = "photon_auth_invalid"
    PHOTON_AUTH_EXPIRED = "photon_auth_expired"
    PHOTON_AUTH_REVOKED = "photon_auth_revoked"
    RPC_RATE_EXCEEDED = "rpc_rate_exceeded"
    # Session
    SUSPICIOUS_SESSION_ACTIVITY = "suspicious_session_activity"
    HEARTBEAT_MISSED = "heartbeat_missed"
    BAN_ENFORCED = "ban_enforced"
    ADMIN_ACTION = "admin_action"


class SecuritySeverity(StrEnum):
    INFO = "info"
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class EvidenceSource(StrEnum):
    """Provenance classification — a client report is never proof of a clean device."""

    CLIENT_REPORTED = "client_reported"
    PLATFORM_ATTESTED = "platform_attested"
    SERVER_VERIFIED = "server_verified"


class IntegrityResult(StrEnum):
    PASSED = "passed"
    FAILED = "failed"
    UNKNOWN = "unknown"
    ATTESTED = "attested"


class SecurityActionType(StrEnum):
    LOG_EVENT = "log_event"
    INCREASE_RISK = "increase_risk"
    REQUIRE_REAUTH = "require_reauth"
    RESTRICT_SESSION = "restrict_session"
    NOTIFY_DISCONNECT = "notify_disconnect"   # signalled to client on next check
    REVOKE_SESSION = "revoke_session"
    TEMPORARY_BAN = "temporary_ban"
    PERMANENT_BAN = "permanent_ban"
    ADMIN_REVIEW = "admin_review"


class ActionStatus(StrEnum):
    EXECUTED = "executed"
    SKIPPED = "skipped"
    FAILED = "failed"


# --- Bans ------------------------------------------------------------------------

class BanType(StrEnum):
    TEMPORARY = "temporary"
    PERMANENT = "permanent"


class BanIssuerType(StrEnum):
    ORG_MEMBER = "org_member"
    PLATFORM_ADMIN = "platform_admin"
    AUTOMATIC = "automatic"


class AppealStatus(StrEnum):
    PENDING = "pending"
    UNDER_REVIEW = "under_review"
    UPHELD = "upheld"
    LIFTED = "lifted"


# --- Platform administration ------------------------------------------------------

class PlatformAdminRole(StrEnum):
    SUPER_ADMIN = "super_admin"
    SECURITY_OPS = "security_ops"
    SUPPORT = "support"
    READ_ONLY = "read_only"


# --- Licensing ----------------------------------------------------------------------

class PlanPeriod(StrEnum):
    MONTHLY = "monthly"


class SubscriptionStatus(StrEnum):
    TRIALING = "trialing"
    ACTIVE = "active"
    PAST_DUE = "past_due"      # inside grace period
    SUSPENDED = "suspended"    # hard-limited by platform owner
    CANCELED = "canceled"     # customer ended it; stops at period end
    EXPIRED = "expired"


class LicenseStatus(StrEnum):
    ACTIVE = "active"
    SUSPENDED = "suspended"
    REVOKED = "revoked"
    EXPIRED = "expired"


# --- Feature entitlement keys (license_features.feature_key) ------------------------

class FeatureKey(StrEnum):
    API_ACCESS = "api_access"
    BASIC_SECURITY_MONITORING = "basic_security_monitoring"
    ADVANCED_SECURITY_EVENTS = "advanced_security_events"
    SESSION_MONITORING = "session_monitoring"
    ADVANCED_SECURITY_CONFIGURATION = "advanced_security_configuration"
    TEAM_MANAGEMENT = "team_management"
    PRIORITY_SUPPORT = "priority_support"
    CUSTOM_DEPLOYMENT = "custom_deployment"
    PHOTON_INTEGRATION = "photon_integration"
    CUSTOM_IDENTITY_PROVIDERS = "custom_identity_providers"


# Which subscription plans include which features is configured by the
# platform owner through the admin dashboard (license_features table).
