"""Snapshot image handling: base64 decoding, safe storage and resolution."""

import base64
import binascii
import os
import posixpath
import re
import uuid
from datetime import datetime, timezone

from flask import current_app

IMAGE_KIND_PLATE = "plate"
IMAGE_KIND_FULL = "full"

# Payload field candidates per image kind, in preference order. Supports the
# legacy LPR format ("plate_image"/"full_image") and the Regular/ANPR format
# ("license_plate_snapshot"/"full_snapshot"/"vehicle_snapshot").
_EVENT_IMAGE_FIELDS = {
    IMAGE_KIND_PLATE: ("plate_image", "license_plate_snapshot"),
    IMAGE_KIND_FULL: ("full_image", "full_snapshot", "vehicle_snapshot"),
}

# The camera deliverable is a 1080p JPEG; 8 MiB per image is a generous cap
# that still protects the volume from abusive payloads.
MAX_IMAGE_BYTES = 8 * 1024 * 1024
_JPEG_MAGIC = b"\xff\xd8\xff"
_SAFE_KEY_PATTERN = re.compile(r"[^a-z0-9-]")


class ImageProcessingError(Exception):
    """Raised when an incoming image cannot be decoded or is invalid."""


def _decode_base64_image(value):
    """Decode a base64 (or data-URI) image value into JPEG bytes."""
    if not value or not isinstance(value, str):
        return None

    text = value.strip()
    if text.startswith("data:"):
        _, _, text = text.partition(",")
    text = "".join(text.split())

    if not text:
        return None

    try:
        data = base64.b64decode(text, validate=True)
    except (binascii.Error, ValueError) as exc:
        raise ImageProcessingError("Image value is not valid base64") from exc

    if len(data) > MAX_IMAGE_BYTES:
        raise ImageProcessingError("Image exceeds the maximum allowed size")
    if not data.startswith(_JPEG_MAGIC):
        raise ImageProcessingError("Image is not a JPEG")

    return data


def _is_image_placeholder(value):
    """True for missing / camera placeholder values ('-', '--')."""
    return not isinstance(value, str) or value.strip() in ("", "-", "--")


def store_event_images(camera_key, payload):
    """Persist payload images to the snapshot volume.

    Supports both camera payload generations:

    * legacy LPR: ``plate_image`` / ``full_image``
    * Regular (ANPR): ``license_plate_snapshot`` / ``full_snapshot`` /
      ``vehicle_snapshot``

    Returns {"plate": relpath, "full": relpath} for the images that were
    stored. Individual malformed images are skipped (logged) so a camera
    firmware quirk never drops the analytics event itself.
    """
    stored = {}

    for kind, fields in _EVENT_IMAGE_FIELDS.items():
        raw_value = None
        for field in fields:
            candidate = payload.get(field)
            if not _is_image_placeholder(candidate):
                raw_value = candidate
                break

        if raw_value is None:
            continue

        try:
            data = _decode_base64_image(raw_value)
        except ImageProcessingError as exc:
            current_app.logger.warning(
                "Skipping %s image for camera '%s': %s", kind, camera_key, exc
            )
            continue

        if not data:
            continue

        stored[kind] = _write_image(camera_key, data, kind)

    return stored


def store_image(camera_key, raw_value, kind):
    """Store a single base64 image (e.g. a counting-report snapshot).

    Lenient by design: malformed images are logged and skipped (returns None)
    so the report itself is never dropped.
    """
    if _is_image_placeholder(raw_value):
        return None

    try:
        data = _decode_base64_image(raw_value)
    except ImageProcessingError as exc:
        current_app.logger.warning(
            "Skipping %s image for camera '%s': %s", kind, camera_key, exc
        )
        return None

    if not data:
        return None

    return _write_image(camera_key, data, kind)


def _write_image(camera_key, data, kind):
    """Write JPEG bytes to the dated snapshot directory; returns relpath."""
    root = current_app.config["SNAPSHOT_ROOT"]
    now = datetime.now(timezone.utc)
    safe_key = _SAFE_KEY_PATTERN.sub("", (camera_key or "").lower()) or "camera"

    relative_dir = posixpath.join(safe_key, f"{now:%Y}", f"{now:%m}", f"{now:%d}")
    absolute_dir = os.path.join(root, *relative_dir.split("/"))

    filename = f"{uuid.uuid4().hex}_{kind}.jpg"
    os.makedirs(absolute_dir, exist_ok=True)
    with open(os.path.join(absolute_dir, filename), "wb") as handle:
        handle.write(data)

    return posixpath.join(relative_dir, filename)


def resolve_snapshot_path(relative_path):
    """Resolve a stored relative path to an absolute file path.

    Returns None when the path is empty, missing, or escapes the snapshot
    root (path-traversal protection).
    """
    if not relative_path:
        return None

    root = os.path.realpath(current_app.config["SNAPSHOT_ROOT"])
    candidate = os.path.realpath(os.path.join(root, relative_path))

    if candidate != root and not candidate.startswith(root + os.sep):
        return None
    if not os.path.isfile(candidate):
        return None
    return candidate


def delete_snapshots(relative_paths):
    """Best-effort cleanup of stored files (used when a DB commit fails)."""
    for relative_path in relative_paths or ():
        path = resolve_snapshot_path(relative_path)
        if path is None:
            continue
        try:
            os.remove(path)
        except OSError:
            current_app.logger.warning("Could not remove orphaned snapshot %s", path)
