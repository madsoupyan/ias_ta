"""User management (admin CRUD with safety guards)."""

import re

from extensions import db
from models import ROLE_ADMIN, ROLE_CHOICES, User
from services import auth_service

USERNAME_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{2,63}$")
MIN_PASSWORD_LENGTH = 8


class UserValidationError(Exception):
    def __init__(self, code, message, status=400):
        super().__init__(message)
        self.code = code
        self.message = message
        self.status = status


def _validate_username(username):
    username = (username or "").strip()
    if not USERNAME_PATTERN.match(username):
        raise UserValidationError(
            "INVALID_USERNAME",
            "Username must be 3-64 characters using letters, digits, dots, dashes or underscores.",
        )
    return username


def _validate_password(password):
    password = password or ""
    if len(password) < MIN_PASSWORD_LENGTH:
        raise UserValidationError(
            "INVALID_PASSWORD",
            f"Password must be at least {MIN_PASSWORD_LENGTH} characters.",
        )
    return password


def _validate_role(role):
    role = (role or "").strip().lower()
    if role not in ROLE_CHOICES:
        raise UserValidationError("INVALID_ROLE", "Role must be 'admin' or 'viewer'.")
    return role


def _active_admin_count(exclude_user_id=None):
    query = User.query.filter_by(role=ROLE_ADMIN, is_active=True)
    if exclude_user_id is not None:
        query = query.filter(User.id != exclude_user_id)
    return query.count()


def list_users():
    return User.query.order_by(User.username.asc()).all()


def get_user(user_id):
    return db.session.get(User, user_id)


def create_user(username, password, role, display_name=""):
    username = _validate_username(username)
    password = _validate_password(password)
    role = _validate_role(role)

    existing = User.query.filter(db.func.lower(User.username) == username.lower()).first()
    if existing is not None:
        raise UserValidationError("DUPLICATE_USERNAME", "That username is already in use.", 409)

    user = User(
        username=username,
        display_name=(display_name or "").strip() or username,
        role=role,
        is_active=True,
    )
    user.set_password(password)
    db.session.add(user)
    db.session.commit()
    return user


def update_user(user, data, acting_user):
    """Apply a partial update. ``data`` keys: display_name, role, is_active, password."""
    if user is None:
        raise UserValidationError("USER_NOT_FOUND", "User not found.", 404)

    if "display_name" in data:
        user.display_name = (data.get("display_name") or "").strip() or user.username

    if "role" in data:
        new_role = _validate_role(data.get("role"))
        if new_role != user.role:
            if user.id == acting_user.id:
                raise UserValidationError("CANNOT_CHANGE_OWN_ROLE", "You cannot change your own role.")
            if user.is_admin and new_role != ROLE_ADMIN and _active_admin_count(exclude_user_id=user.id) == 0:
                raise UserValidationError(
                    "LAST_ADMIN",
                    "At least one active administrator account is required.",
                )
            user.role = new_role

    if "is_active" in data:
        new_active = bool(data.get("is_active"))
        if new_active != user.is_active:
            if not new_active and user.id == acting_user.id:
                raise UserValidationError("CANNOT_DEACTIVATE_SELF", "You cannot deactivate your own account.")
            if (
                not new_active
                and user.is_admin
                and _active_admin_count(exclude_user_id=user.id) == 0
            ):
                raise UserValidationError(
                    "LAST_ADMIN",
                    "At least one active administrator account is required.",
                )
            user.is_active = new_active
            if not new_active:
                # Invalidate any lingering sessions for the disabled account.
                auth_service.revoke_all_user_tokens(user.id)

    if data.get("password"):
        password = _validate_password(data.get("password"))
        user.set_password(password)
        user.failed_login_attempts = 0
        user.locked_until = None
        auth_service.revoke_all_user_tokens(user.id)

    db.session.commit()
    return user


def delete_user(user, acting_user):
    if user is None:
        raise UserValidationError("USER_NOT_FOUND", "User not found.", 404)
    if user.id == acting_user.id:
        raise UserValidationError("CANNOT_DELETE_SELF", "You cannot delete your own account.")
    if user.is_admin and user.is_active and _active_admin_count(exclude_user_id=user.id) == 0:
        raise UserValidationError(
            "LAST_ADMIN",
            "At least one active administrator account is required.",
        )
    db.session.delete(user)
    db.session.commit()
