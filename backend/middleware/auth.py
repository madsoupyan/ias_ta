"""Request authentication helpers (JWT access tokens)."""

from functools import wraps

import jwt
from flask import current_app, g, jsonify, request

from models import User
from extensions import db


def error_response(message, code, status):
    response = jsonify({"code": code, "message": message})
    response.status_code = status
    return response


def get_bearer_token():
    header = request.headers.get("Authorization", "")
    if not header.lower().startswith("bearer "):
        return ""
    return header[7:].strip()


def decode_access_token(token):
    """Decode and validate an access JWT; raises jwt exceptions on failure."""
    return jwt.decode(
        token,
        current_app.config["JWT_SECRET"],
        algorithms=["HS256"],
        options={"require": ["exp", "sub", "type"]},
    )


def _authenticate_request():
    """Return (user, error_response). Exactly one of them is not None."""
    token = get_bearer_token()
    if not token:
        return None, error_response("Authentication required.", "AUTH_REQUIRED", 401)

    try:
        payload = decode_access_token(token)
    except jwt.ExpiredSignatureError:
        return None, error_response("Access token expired.", "TOKEN_EXPIRED", 401)
    except jwt.InvalidTokenError:
        return None, error_response("Invalid access token.", "INVALID_TOKEN", 401)

    if payload.get("type") != "access":
        return None, error_response("Invalid access token.", "INVALID_TOKEN", 401)

    try:
        user_id = int(payload["sub"])
    except (TypeError, ValueError):
        return None, error_response("Invalid access token.", "INVALID_TOKEN", 401)

    user = db.session.get(User, user_id)
    if user is None or not user.is_active:
        return None, error_response("Account is inactive.", "ACCOUNT_INACTIVE", 401)

    return user, None


def require_auth(view):
    """Decorator: require a valid Bearer access token."""

    @wraps(view)
    def wrapper(*args, **kwargs):
        user, error = _authenticate_request()
        if error is not None:
            return error
        g.current_user = user
        return view(*args, **kwargs)

    return wrapper


def require_admin(view):
    """Decorator: require a valid Bearer access token with the admin role."""

    @wraps(view)
    def wrapper(*args, **kwargs):
        user, error = _authenticate_request()
        if error is not None:
            return error
        if not user.is_admin:
            return error_response("Administrator access required.", "FORBIDDEN", 403)
        g.current_user = user
        return view(*args, **kwargs)

    return wrapper
