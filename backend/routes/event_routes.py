"""Event snapshot image delivery (authenticated)."""

import os

from flask import Blueprint, jsonify, send_file

from extensions import db
from middleware.auth import require_auth
from models import VehicleEvent
from services import image_service

bp = Blueprint("events", __name__, url_prefix="/api/events")

_IMAGE_FIELDS = {
    image_service.IMAGE_KIND_PLATE: "plate_image_path",
    image_service.IMAGE_KIND_FULL: "full_image_path",
}


def _not_found(message="Image not found."):
    response = jsonify({"code": "IMAGE_NOT_FOUND", "message": message})
    response.status_code = 404
    return response


@bp.get("/<int:event_id>/image/<string:kind>")
@require_auth
def event_image(event_id, kind):
    field = _IMAGE_FIELDS.get(kind)
    if field is None:
        return _not_found("Unknown image kind.")

    event = db.session.get(VehicleEvent, event_id)
    if event is None:
        return _not_found()

    path = image_service.resolve_snapshot_path(getattr(event, field))
    if path is None:
        return _not_found()

    response = send_file(
        path,
        mimetype="image/jpeg",
        conditional=True,
        etag=True,
        last_modified=os.path.getmtime(path),
        max_age=3600,
    )
    # Snapshots are per-user content: never allow shared caches to keep them.
    response.cache_control.public = False
    response.cache_control.private = True
    return response
