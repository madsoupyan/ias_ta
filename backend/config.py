"""Application configuration loaded from environment variables."""

import os
import re

# Camera keys are lowercase URL-safe slugs (used inside ingest URLs).
CAMERA_KEY_PATTERN = re.compile(r"^[a-z0-9][a-z0-9-]{0,62}$")
_CAMERA_ENV_PATTERN = re.compile(r"^CAMERA_(\d+)_KEY$")


def as_bool(value, default=False):
    """Parse a boolean-ish environment value."""
    if value is None:
        return default
    return str(value).strip().lower() in {"1", "true", "yes", "on"}


def load_cameras_from_env():
    """Build the camera list from CAMERA_<n>_* environment variables.

    Returns a list of {key, name, secret, lanes} dicts ordered by their number.
    ``lanes`` is the ordered list of global lane numbers served by that
    camera's counting regions (payload ``lane_1..lane_N``).
    Raises ValueError when a camera is misconfigured so the container fails
    fast instead of silently dropping ingest traffic.
    """
    indexes = []
    for name in os.environ:
        match = _CAMERA_ENV_PATTERN.match(name)
        if match:
            indexes.append(int(match.group(1)))

    cameras = []
    seen_keys = set()
    seen_lanes = {}

    for index in sorted(set(indexes)):
        prefix = f"CAMERA_{index}_"
        key = (os.environ.get(f"{prefix}KEY") or "").strip().lower()
        name = (os.environ.get(f"{prefix}NAME") or "").strip()
        secret = (os.environ.get(f"{prefix}SECRET") or "").strip()
        lanes_raw = (os.environ.get(f"{prefix}LANES") or "").strip()

        if not key:
            continue

        if not CAMERA_KEY_PATTERN.match(key):
            raise ValueError(
                f"{prefix}KEY '{key}' is invalid: use lowercase letters, digits and dashes"
            )
        if not secret:
            raise ValueError(f"{prefix}SECRET is required for camera '{key}'")
        if len(secret) < 8:
            raise ValueError(f"{prefix}SECRET must be at least 8 characters")
        if key in seen_keys:
            raise ValueError(f"Duplicate camera key '{key}' in environment")

        lanes = []
        if lanes_raw:
            for part in lanes_raw.split(","):
                part = part.strip()
                if not part:
                    continue
                try:
                    lane_number = int(part)
                except ValueError:
                    raise ValueError(
                        f"{prefix}LANES entry '{part}' is not a number"
                    ) from None
                if lane_number < 0:
                    raise ValueError(f"{prefix}LANES entries must be >= 0")
                if lane_number in seen_lanes:
                    raise ValueError(
                        f"Lane {lane_number} is mapped to more than one camera "
                        f"('{seen_lanes[lane_number]}' and '{key}')"
                    )
                seen_lanes[lane_number] = key
                lanes.append(lane_number)

        seen_keys.add(key)
        cameras.append(
            {
                "key": key,
                "name": name or key.replace("-", " ").title(),
                "secret": secret,
                "lanes": lanes,
            }
        )

    return cameras


class Config:
    """Default configuration; every value can be overridden from the env."""

    # --- Flask -----------------------------------------------------------
    SECRET_KEY = os.environ.get("SECRET_KEY", "ias-traffic-internal-secret")
    MAX_CONTENT_LENGTH = int(os.environ.get("MAX_CONTENT_LENGTH_MB", "12")) * 1024 * 1024
    LOG_LEVEL = os.environ.get("LOG_LEVEL", "INFO")

    # --- Database --------------------------------------------------------
    SQLALCHEMY_DATABASE_URI = os.environ.get(
        "DATABASE_URL",
        "postgresql+psycopg2://ias_traffic:ias_traffic_dev_password@localhost:5432/ias_traffic",
    )
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SQLALCHEMY_ENGINE_OPTIONS = {
        "pool_pre_ping": True,
        "pool_recycle": 1800,
    }

    # --- Auth ------------------------------------------------------------
    JWT_SECRET = os.environ.get("JWT_SECRET", "")
    ACCESS_TOKEN_MINUTES = int(os.environ.get("ACCESS_TOKEN_MINUTES", "15"))
    REFRESH_TOKEN_DAYS = int(os.environ.get("REFRESH_TOKEN_DAYS", "14"))
    COOKIE_SECURE = as_bool(os.environ.get("COOKIE_SECURE"), default=True)
    COOKIE_DOMAIN = os.environ.get("COOKIE_DOMAIN") or None
    LOGIN_MAX_ATTEMPTS = int(os.environ.get("LOGIN_MAX_ATTEMPTS", "5"))
    LOGIN_LOCKOUT_MINUTES = int(os.environ.get("LOGIN_LOCKOUT_MINUTES", "15"))

    # --- Bootstrap admin ---------------------------------------------------
    ADMIN_USERNAME = os.environ.get("ADMIN_USERNAME", "admin")
    ADMIN_PASSWORD = os.environ.get("ADMIN_PASSWORD", "")
    ADMIN_DISPLAY_NAME = os.environ.get("ADMIN_DISPLAY_NAME", "Administrator")

    # --- Cameras & snapshots ----------------------------------------------
    CAMERAS = load_cameras_from_env()
    SNAPSHOT_ROOT = os.environ.get("SNAPSHOT_ROOT", "/data/snapshots")
    # Counting uploads can carry a ~0.5 MB snapshot every few seconds; keep
    # them off by default to protect disk space (they are not shown anywhere).
    COUNTING_STORE_SNAPSHOTS = as_bool(
        os.environ.get("COUNTING_STORE_SNAPSHOTS"), default=False
    )
