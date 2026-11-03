"""Camera registry: sync from configuration and lookups."""

from flask import current_app

from extensions import db
from models import Camera


def sync_cameras(camera_configs):
    """Upsert cameras from configuration.

    Cameras that disappear from the configuration are deactivated (their
    events are kept). Returns (created, updated, deactivated) counts.
    """
    existing = {camera.key: camera for camera in Camera.query.all()}
    seen_keys = set()
    created = 0
    updated = 0

    for config in camera_configs:
        key = config["key"]
        seen_keys.add(key)
        camera = existing.get(key)

        if camera is None:
            db.session.add(Camera(key=key, name=config["name"], is_active=True))
            created += 1
            continue

        changed = False
        if camera.name != config["name"]:
            camera.name = config["name"]
            changed = True
        if not camera.is_active:
            camera.is_active = True
            changed = True
        if changed:
            updated += 1

    deactivated = 0
    for key, camera in existing.items():
        if key not in seen_keys and camera.is_active:
            camera.is_active = False
            deactivated += 1

    db.session.commit()
    return created, updated, deactivated


def find_camera(key, active_only=True):
    """Look up a camera by its key (slug)."""
    query = Camera.query.filter_by(key=(key or "").strip().lower())
    if active_only:
        query = query.filter_by(is_active=True)
    return query.first()


def list_cameras(include_inactive=False):
    query = Camera.query
    if not include_inactive:
        query = query.filter_by(is_active=True)
    return query.order_by(Camera.key.asc()).all()


def camera_secrets():
    """Map of camera key -> configured ingest secret."""
    return {config["key"]: config["secret"] for config in current_app.config.get("CAMERAS", [])}
