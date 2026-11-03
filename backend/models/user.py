"""User accounts and role definitions."""

from werkzeug.security import check_password_hash, generate_password_hash

from extensions import db
from utils import utcnow

ROLE_ADMIN = "admin"
ROLE_VIEWER = "viewer"
ROLE_CHOICES = (ROLE_ADMIN, ROLE_VIEWER)

ROLE_PERMISSIONS = {
    ROLE_ADMIN: ("traffic:read", "users:manage"),
    ROLE_VIEWER: ("traffic:read",),
}


class User(db.Model):
    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(64), unique=True, nullable=False, index=True)
    display_name = db.Column(db.String(120), nullable=False, default="")
    password_hash = db.Column(db.String(255), nullable=False)
    role = db.Column(db.String(20), nullable=False, default=ROLE_VIEWER, index=True)
    is_active = db.Column(db.Boolean, nullable=False, default=True)
    failed_login_attempts = db.Column(db.Integer, nullable=False, default=0)
    locked_until = db.Column(db.DateTime, nullable=True)
    last_login_at = db.Column(db.DateTime, nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)
    updated_at = db.Column(db.DateTime, nullable=False, default=utcnow, onupdate=utcnow)

    refresh_tokens = db.relationship(
        "RefreshToken",
        back_populates="user",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )

    @property
    def is_admin(self):
        return self.role == ROLE_ADMIN

    @property
    def permissions(self):
        return list(ROLE_PERMISSIONS.get(self.role, ()))

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)

    def to_dict(self):
        return {
            "id": self.id,
            "username": self.username,
            "display_name": self.display_name,
            "role": self.role,
            "is_active": self.is_active,
            "permissions": self.permissions,
            "last_login_at": self.last_login_at.isoformat(timespec="seconds") + "Z"
            if self.last_login_at
            else None,
            "created_at": self.created_at.isoformat(timespec="seconds") + "Z"
            if self.created_at
            else None,
        }

    def __repr__(self):
        return f"<User {self.username} ({self.role})>"
