"""Authentication flow tests: login, lockout, refresh rotation, logout."""

from tests.conftest import ADMIN_PASSWORD
from tests.helpers import auth_headers

REFRESH_COOKIE = "ias_traffic_refresh"
CSRF_HEADERS = {"X-Requested-With": "XMLHttpRequest"}


def _login(client, username="admin", password=ADMIN_PASSWORD):
    return client.post("/api/auth/login", json={"username": username, "password": password})


def test_login_success_returns_token_and_cookie(client, admin):
    response = _login(client)

    assert response.status_code == 200
    body = response.get_json()
    assert body["authenticated"] is True
    assert body["access_token"]
    assert body["user"]["username"] == "admin"
    assert body["user"]["role"] == "admin"
    assert "traffic:read" in body["user"]["permissions"]
    assert "users:manage" in body["user"]["permissions"]

    set_cookie = response.headers.get("Set-Cookie", "")
    assert REFRESH_COOKIE in set_cookie
    assert "HttpOnly" in set_cookie
    assert "SameSite=Strict" in set_cookie


def test_login_wrong_password_rejected(client, admin):
    response = _login(client, password="wrong-password")

    assert response.status_code == 401
    assert response.get_json()["code"] == "INVALID_CREDENTIALS"


def test_login_locks_account_after_repeated_failures(client, admin):
    for _ in range(2):
        assert _login(client, password="wrong-password").status_code == 401

    # Third failure crosses LOGIN_MAX_ATTEMPTS (3) and locks the account.
    assert _login(client, password="wrong-password").status_code == 401

    # Locked accounts keep returning a generic error (no account
    # enumeration), even when the correct password is supplied.
    locked = _login(client)
    assert locked.status_code == 401
    assert locked.get_json()["code"] == "INVALID_CREDENTIALS"


def test_disabled_account_login_is_generic(app, client, admin):
    with app.app_context():
        from extensions import db as test_db
        from models import User
        from services import user_service

        user_service.create_user("disabled1", "disabled-password-123", "viewer")
        user = User.query.filter_by(username="disabled1").first()
        user.is_active = False
        test_db.session.commit()

    response = _login(client, "disabled1", "disabled-password-123")
    assert response.status_code == 401
    assert response.get_json()["code"] == "INVALID_CREDENTIALS"


def test_me_requires_valid_token(client, admin_token):
    assert client.get("/api/auth/me").status_code == 401
    assert client.get("/api/auth/me", headers=auth_headers("junk")).status_code == 401

    response = client.get("/api/auth/me", headers=auth_headers(admin_token))
    assert response.status_code == 200
    assert response.get_json()["user"]["username"] == "admin"


def test_refresh_requires_csrf_header(client, admin):
    _login(client)

    assert client.post("/api/auth/refresh").status_code == 400
    assert (
        client.post("/api/auth/refresh", headers=CSRF_HEADERS).status_code == 200
    )


def test_refresh_rotates_token_and_detects_reuse(client, admin):
    login_response = _login(client)
    assert login_response.status_code == 200

    # Keep a copy of the original refresh cookie value.
    original_cookie = client.get_cookie(REFRESH_COOKIE, path="/api/auth")
    assert original_cookie is not None
    original_value = original_cookie.value

    first_refresh = client.post("/api/auth/refresh", headers=CSRF_HEADERS)
    assert first_refresh.status_code == 200
    rotated_cookie = client.get_cookie(REFRESH_COOKIE, path="/api/auth")
    assert rotated_cookie.value != original_value

    # Replaying the old token is treated as theft: it 401s and revokes the
    # session that was issued during the legitimate rotation.
    client.set_cookie(REFRESH_COOKIE, original_value, path="/api/auth")
    replay = client.post("/api/auth/refresh", headers=CSRF_HEADERS)
    assert replay.status_code == 401

    client.set_cookie(REFRESH_COOKIE, rotated_cookie.value, path="/api/auth")
    after_reuse = client.post("/api/auth/refresh", headers=CSRF_HEADERS)
    assert after_reuse.status_code == 401


def test_logout_revokes_refresh_token(client, admin):
    _login(client)

    logout = client.post("/api/auth/logout", headers=CSRF_HEADERS)
    assert logout.status_code == 200

    refresh = client.post("/api/auth/refresh", headers=CSRF_HEADERS)
    assert refresh.status_code == 401
