"""Authentication endpoints.

Session model:
  * Short-lived access JWT returned in the response body (kept in JS memory).
  * Rotating refresh token stored in an httpOnly, Secure, SameSite=Strict
    cookie scoped to /api/auth.

The cookie-bearing endpoints additionally require a custom header
(``X-Requested-With``), which browsers will not attach cross-site without a
CORS preflight that this API never grants - a robust CSRF defense.
"""

from flask import Blueprint, current_app, g, jsonify, request

from middleware.auth import require_auth
from services import auth_service
from utils import iso_utc, utcnow

bp = Blueprint("auth", __name__, url_prefix="/api/auth")

REFRESH_COOKIE_NAME = "ias_traffic_refresh"
REFRESH_COOKIE_PATH = "/api/auth"
CSRF_HEADER = "X-Requested-With"
CSRF_HEADER_VALUE = "XMLHttpRequest"


def _auth_error_response(error):
    body = {
        "code": error.code,
        "message": error.message,
    }
    body.update(error.details or {})
    response = jsonify(body)
    response.status_code = error.status
    return response


def _require_csrf_header():
    """Return an error response when the custom anti-CSRF header is missing."""
    if request.headers.get(CSRF_HEADER, "").strip() != CSRF_HEADER_VALUE:
        response = jsonify(
            {
                "code": "CSRF_HEADER_REQUIRED",
                "message": f"The {CSRF_HEADER} header is required for this endpoint.",
            }
        )
        response.status_code = 400
        return response
    return None


def _set_refresh_cookie(response, raw_token, max_age_seconds):
    response.set_cookie(
        REFRESH_COOKIE_NAME,
        raw_token,
        max_age=int(max_age_seconds),
        httponly=True,
        secure=bool(current_app.config["COOKIE_SECURE"]),
        samesite="Strict",
        path=REFRESH_COOKIE_PATH,
        domain=current_app.config.get("COOKIE_DOMAIN"),
    )


def _clear_refresh_cookie(response):
    response.delete_cookie(
        REFRESH_COOKIE_NAME,
        path=REFRESH_COOKIE_PATH,
        domain=current_app.config.get("COOKIE_DOMAIN"),
    )


@bp.post("/login")
def login():
    data = request.get_json(silent=True) or {}
    username = str(data.get("username") or "")
    password = str(data.get("password") or "")

    try:
        user = auth_service.authenticate(username, password)
    except auth_service.AuthError as error:
        return _auth_error_response(error)

    access_token, expires_at = auth_service.issue_access_token(user)
    raw_refresh, record = auth_service.issue_refresh_token(
        user,
        user_agent=request.headers.get("User-Agent", ""),
        ip_address=request.remote_addr or "",
    )

    response = jsonify(
        {
            "authenticated": True,
            "access_token": access_token,
            "expires_at": iso_utc(expires_at),
            "user": user.to_dict(),
        }
    )
    max_age = int((record.expires_at - utcnow()).total_seconds())
    _set_refresh_cookie(response, raw_refresh, max_age)
    return response


@bp.post("/refresh")
def refresh():
    csrf_error = _require_csrf_header()
    if csrf_error is not None:
        return csrf_error

    raw_token = request.cookies.get(REFRESH_COOKIE_NAME)
    try:
        user, new_raw_token, record = auth_service.rotate_refresh_token(
            raw_token,
            user_agent=request.headers.get("User-Agent", ""),
            ip_address=request.remote_addr or "",
        )
    except auth_service.AuthError as error:
        response = _auth_error_response(error)
        _clear_refresh_cookie(response)
        return response

    access_token, expires_at = auth_service.issue_access_token(user)
    response = jsonify(
        {
            "authenticated": True,
            "access_token": access_token,
            "expires_at": iso_utc(expires_at),
            "user": user.to_dict(),
        }
    )
    max_age = int((record.expires_at - utcnow()).total_seconds())
    _set_refresh_cookie(response, new_raw_token, max_age)
    return response


@bp.post("/logout")
def logout():
    csrf_error = _require_csrf_header()
    if csrf_error is not None:
        return csrf_error

    raw_token = request.cookies.get(REFRESH_COOKIE_NAME)
    auth_service.revoke_refresh_token(raw_token)
    response = jsonify({"authenticated": False})
    _clear_refresh_cookie(response)
    return response


@bp.get("/me")
@require_auth
def me():
    return jsonify({"user": g.current_user.to_dict()})
