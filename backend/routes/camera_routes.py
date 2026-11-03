"""Camera listing and per-camera event history."""

from flask import Blueprint, jsonify, request

from middleware.auth import require_auth
from services import camera_service, event_service
from utils import to_int

bp = Blueprint("cameras", __name__, url_prefix="/api/cameras")


@bp.get("")
@require_auth
def list_cameras():
    cameras = []
    for camera in camera_service.list_cameras():
        latest_event = event_service.get_latest_event(camera)
        cameras.append(camera.to_dict(event_service.serialize_event(latest_event)))
    return jsonify({"cameras": cameras})


@bp.get("/<camera_key>/events")
@require_auth
def camera_events(camera_key):
    camera = camera_service.find_camera(camera_key, active_only=False)
    if camera is None:
        response = jsonify({"code": "CAMERA_NOT_FOUND", "message": "Camera not found."})
        response.status_code = 404
        return response

    page = max(1, to_int(request.args.get("page")) or 1)
    per_page = max(1, min(100, to_int(request.args.get("per_page")) or 10))

    pagination = event_service.paginate_events(camera, page=page, per_page=per_page)

    return jsonify(
        {
            "camera": {"key": camera.key, "name": camera.name},
            "items": [event_service.serialize_event(event) for event in pagination.items],
            "page": pagination.page,
            "per_page": pagination.per_page,
            "total": pagination.total,
            "pages": pagination.pages,
            "has_next": pagination.has_next,
            "has_prev": pagination.has_prev,
        }
    )
