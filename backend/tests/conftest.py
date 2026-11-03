"""Shared pytest fixtures.

The app runs against in-memory SQLite with a temp directory as the snapshot
volume, so tests never touch PostgreSQL or the real filesystem.
"""

import os
import sys
from pathlib import Path

import pytest

# The application factory reads configuration at import time.
os.environ.setdefault("JWT_SECRET", "test-jwt-secret-for-unit-tests-0123456789abcd")
os.environ.setdefault("ADMIN_PASSWORD", "admin-password-123")

BACKEND_ROOT = Path(__file__).resolve().parents[1]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from sqlalchemy.pool import StaticPool  # noqa: E402

from extensions import db as _db  # noqa: E402
from services import camera_service  # noqa: E402
from wsgi import create_app  # noqa: E402

TEST_CAMERAS = [
    {"key": "camera-1", "name": "Camera 1", "secret": "test-secret-camera-1", "lanes": [1, 2]},
    {"key": "camera-2", "name": "Camera 2", "secret": "test-secret-camera-2", "lanes": [3, 4, 5]},
]

ADMIN_PASSWORD = "admin-password-123"
VIEWER_PASSWORD = "viewer-password-123"


@pytest.fixture()
def app(tmp_path):
    application = create_app(
        TESTING=True,
        JWT_SECRET="test-jwt-secret-for-unit-tests-0123456789abcd",
        SQLALCHEMY_DATABASE_URI="sqlite://",
        SQLALCHEMY_ENGINE_OPTIONS={
            "poolclass": StaticPool,
            "connect_args": {"check_same_thread": False},
        },
        SNAPSHOT_ROOT=str(tmp_path / "snapshots"),
        CAMERAS=TEST_CAMERAS,
        COOKIE_SECURE=False,
        COOKIE_DOMAIN=None,
        ACCESS_TOKEN_MINUTES=15,
        REFRESH_TOKEN_DAYS=1,
        LOGIN_MAX_ATTEMPTS=3,
        LOGIN_LOCKOUT_MINUTES=15,
        ADMIN_USERNAME="admin",
        ADMIN_PASSWORD=ADMIN_PASSWORD,
        ADMIN_DISPLAY_NAME="Test Admin",
    )

    with application.app_context():
        _db.create_all()
        camera_service.sync_cameras(TEST_CAMERAS)
        yield application
        _db.session.remove()
        _db.drop_all()


@pytest.fixture()
def client(app):
    return app.test_client()


@pytest.fixture()
def admin(app):
    """Bootstrap the administrator; returns the user id."""
    with app.app_context():
        from models import User
        from seed import seed_admin

        seed_admin()
        return User.query.filter_by(username="admin").first().id


@pytest.fixture()
def admin_token(client, admin):
    response = client.post(
        "/api/auth/login",
        json={"username": "admin", "password": ADMIN_PASSWORD},
    )
    assert response.status_code == 200, response.get_json()
    return response.get_json()["access_token"]


@pytest.fixture()
def viewer_token(app, client, admin):
    with app.app_context():
        from services import user_service

        user_service.create_user("viewer1", VIEWER_PASSWORD, "viewer")

    response = client.post(
        "/api/auth/login",
        json={"username": "viewer1", "password": VIEWER_PASSWORD},
    )
    assert response.status_code == 200, response.get_json()
    return response.get_json()["access_token"]
