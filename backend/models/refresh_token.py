"""Refresh-token records backing the httpOnly refresh cookie.

Only a SHA-256 hash of each token is persisted, so a database leak does not
expose usable session tokens. Tokens are rotated on every refresh and can be
revoked server-side (logout, reuse detection, password reset).
"""

import hashlib
import secrets
from datetime import timedelta

from extensions import db
from utils import utcnow


class RefreshToken(db.Model):
    __tablename__ = "refresh_tokens"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    token_hash = db.Column(db.String(64), unique=True, nullable=False, index=True)
    expires_at = db.Column(db.DateTime, nullable=False)
    revoked_at = db.Column(db.DateTime, nullable=True)
    user_agent = db.Column(db.String(255), nullable=True)
    ip_address = db.Column(db.String(64), nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)

    user = db.relationship("User", back_populates="refresh_tokens")

    @staticmethod
    def hash_token(raw_token):
        return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()

    @classmethod
    def issue(cls, user, lifetime_days, user_agent=None, ip_address=None):
        """Create a new refresh token; returns (raw_token, record)."""
        raw_token = secrets.token_urlsafe(48)
        record = cls(
            user_id=user.id,
            token_hash=cls.hash_token(raw_token),
            expires_at=utcnow() + timedelta(days=lifetime_days),
            user_agent=(user_agent or "")[:255] or None,
            ip_address=(ip_address or "")[:64] or None,
        )
        db.session.add(record)
        return raw_token, record

    @classmethod
    def find_active(cls, raw_token):
        """Return an unexpired, unrevoked record for ``raw_token`` or None."""
        if not raw_token:
            return None
        record = cls.query.filter_by(token_hash=cls.hash_token(raw_token)).first()
        if record is None or not record.is_active:
            return None
        return record

    @classmethod
    def find_any(cls, raw_token):
        if not raw_token:
            return None
        return cls.query.filter_by(token_hash=cls.hash_token(raw_token)).first()

    @property
    def is_active(self):
        return self.revoked_at is None and self.expires_at > utcnow()

    def revoke(self):
        self.revoked_at = utcnow()
