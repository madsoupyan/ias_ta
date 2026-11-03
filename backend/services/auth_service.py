"""Authentication: login, lockout handling and JWT/refresh-token lifecycle."""

from datetime import datetime, timedelta, timezone

import jwt
from flask import current_app, has_request_context, request
from werkzeug.security import generate_password_hash

from extensions import db
from models import RefreshToken, User
from utils import utcnow

# Precomputed hash used to equalize timing when the username does not exist
# (mitigates user enumeration via response timing).
_DUMMY_HASH = generate_password_hash("timing-equalizer")


def _client_ip():
    """Best-effort client address for security logging."""
    if not has_request_context():
        return "-"
    return request.remote_addr or "-"


class AuthError(Exception):
    """Authentication failure carrying an API-ready code/message/status."""

    def __init__(self, code, message, status=401, details=None):
        super().__init__(message)
        self.code = code
        self.message = message
        self.status = status
        self.details = details or {}


def authenticate(username, password):
    """Validate credentials and manage the failed-attempt lockout.

    Returns the User on success, raises AuthError otherwise.

    Account state (locked / disabled / unknown) is never revealed to
    unauthenticated callers; every rejection is a generic
    ``INVALID_CREDENTIALS`` so account names cannot be enumerated. The real
    reason is written to the security log for operators.
    """
    username = (username or "").strip()
    password = password or ""

    user = (
        User.query.filter(db.func.lower(User.username) == username.lower()).first()
        if username
        else None
    )

    if user is None:
        # Burn comparable CPU time so unknown usernames are not faster.
        User(password_hash=_DUMMY_HASH).check_password(password)
        current_app.logger.warning(
            "security: login failed for unknown username '%s' (ip=%s)",
            username[:64],
            _client_ip(),
        )
        raise AuthError("INVALID_CREDENTIALS", "Invalid username or password.", 401)

    now = utcnow()
    locked = bool(user.locked_until and user.locked_until > now)
    disabled = not user.is_active

    if locked or disabled:
        # Spend the same CPU as a normal credential check, log the real
        # reason, and return a generic error (no account enumeration).
        User(password_hash=_DUMMY_HASH).check_password(password)
        current_app.logger.warning(
            "security: login rejected for '%s' from %s (account %s)",
            user.username,
            _client_ip(),
            "locked" if locked else "disabled",
        )
        raise AuthError("INVALID_CREDENTIALS", "Invalid username or password.", 401)

    if not user.check_password(password):
        user.failed_login_attempts = (user.failed_login_attempts or 0) + 1
        max_attempts = int(current_app.config["LOGIN_MAX_ATTEMPTS"])
        if user.failed_login_attempts >= max_attempts:
            lockout_minutes = int(current_app.config["LOGIN_LOCKOUT_MINUTES"])
            user.locked_until = now + timedelta(minutes=lockout_minutes)
            user.failed_login_attempts = 0
            current_app.logger.warning(
                "security: account '%s' locked for %s minutes after %s failed "
                "attempts (ip=%s)",
                user.username,
                lockout_minutes,
                max_attempts,
                _client_ip(),
            )
        else:
            current_app.logger.warning(
                "security: failed login for '%s' (ip=%s)",
                user.username,
                _client_ip(),
            )
        db.session.commit()
        raise AuthError("INVALID_CREDENTIALS", "Invalid username or password.", 401)

    user.failed_login_attempts = 0
    user.locked_until = None
    user.last_login_at = now
    db.session.commit()
    current_app.logger.info(
        "security: login succeeded for '%s' (ip=%s)", user.username, _client_ip()
    )
    return user


def issue_access_token(user):
    """Create a short-lived access JWT; returns (token, expires_at)."""
    now = datetime.now(timezone.utc)
    expires_at = now + timedelta(minutes=int(current_app.config["ACCESS_TOKEN_MINUTES"]))
    payload = {
        "sub": str(user.id),
        "type": "access",
        "role": user.role,
        "iat": int(now.timestamp()),
        "exp": int(expires_at.timestamp()),
    }
    token = jwt.encode(payload, current_app.config["JWT_SECRET"], algorithm="HS256")
    return token, expires_at


def issue_refresh_token(user, user_agent="", ip_address=""):
    """Create a persisted refresh token; returns (raw_token, record)."""
    raw_token, record = RefreshToken.issue(
        user,
        lifetime_days=int(current_app.config["REFRESH_TOKEN_DAYS"]),
        user_agent=user_agent,
        ip_address=ip_address,
    )
    db.session.commit()
    return raw_token, record


def rotate_refresh_token(raw_token, user_agent="", ip_address=""):
    """Validate and rotate a refresh token.

    Returns (user, new_raw_token, new_record). Presenting an already-revoked
    token is treated as possible theft: every active session for the user is
    revoked.
    """
    if not raw_token:
        raise AuthError("INVALID_REFRESH_TOKEN", "Missing refresh token.", 401)

    record = RefreshToken.find_any(raw_token)
    if record is None:
        raise AuthError("INVALID_REFRESH_TOKEN", "Refresh token is invalid or expired.", 401)

    if record.revoked_at is not None:
        # Token reuse detected -> revoke all sessions for this user.
        RefreshToken.query.filter_by(user_id=record.user_id, revoked_at=None).update(
            {"revoked_at": utcnow()}, synchronize_session=False
        )
        db.session.commit()
        current_app.logger.warning(
            "security: refresh token reuse detected for user_id=%s (ip=%s); "
            "all sessions revoked",
            record.user_id,
            _client_ip(),
        )
        raise AuthError("INVALID_REFRESH_TOKEN", "Refresh token is invalid or expired.", 401)

    if record.expires_at <= utcnow():
        raise AuthError("INVALID_REFRESH_TOKEN", "Refresh token is invalid or expired.", 401)

    user = db.session.get(User, record.user_id)
    if user is None or not user.is_active:
        raise AuthError("ACCOUNT_DISABLED", "This account has been disabled.", 403)

    record.revoke()
    raw_token_new, new_record = RefreshToken.issue(
        user,
        lifetime_days=int(current_app.config["REFRESH_TOKEN_DAYS"]),
        user_agent=user_agent,
        ip_address=ip_address,
    )
    db.session.commit()
    return user, raw_token_new, new_record


def revoke_refresh_token(raw_token):
    """Revoke a single refresh token (used by logout). Idempotent."""
    record = RefreshToken.find_active(raw_token)
    if record is not None:
        record.revoke()
        db.session.commit()


def revoke_all_user_tokens(user_id):
    """Revoke every active refresh token for a user (password reset, disable)."""
    RefreshToken.query.filter_by(user_id=user_id, revoked_at=None).update(
        {"revoked_at": utcnow()}, synchronize_session=False
    )
