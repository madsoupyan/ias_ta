"""Road violation alert endpoints.

All endpoints are authenticated. ``POST /api/alerts/test`` is a temporary
helper that fabricates an alert so the alert UI can be exercised before the
real Milesight violation payload schema is captured; it will be removed once
the production ingest path is in place.
"""

from datetime import datetime, timezone

from flask import Blueprint, current_app, g, jsonify, request

from middleware.auth import require_auth
from services import alert_service, camera_service
from utils import to_int, utcnow

bp = Blueprint("alerts", __name__, url_prefix="/api/alerts")


def _error(message, code, status):
    response = jsonify({"code": code, "message": message})
    response.status_code = status
    return response


def _parse_query_time(value):
    """Parse an ISO-8601 query timestamp into naive UTC (or None)."""
    text = (value or "").strip()
    if not text:
        return None

    try:
        parsed = datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError:
        return None

    if parsed.tzinfo is not None:
        parsed = parsed.astimezone(timezone.utc).replace(tzinfo=None)
    return parsed


@bp.get("")
@require_auth
def list_alerts():
    status = (request.args.get("status") or "all").strip().lower()
    if status not in ("all", "unresolved", "resolved"):
        return _error("Unknown status filter.", "INVALID_STATUS", 400)

    lane_raw = (request.args.get("lane") or "").strip()
    lane = None
    if lane_raw and lane_raw.lower() != "all":
        lane = to_int(lane_raw)
        if lane is None:
            return _error("Lane filter must be a number.", "INVALID_LANE", 400)

    q = (request.args.get("q") or "").strip()[:64]
    from_dt = _parse_query_time(request.args.get("from"))
    to_dt = _parse_query_time(request.args.get("to"))

    page = max(1, to_int(request.args.get("page")) or 1)
    per_page = max(1, min(100, to_int(request.args.get("per_page")) or 20))

    pagination = alert_service.paginate_alerts(
        status=status,
        q=q,
        lane=lane,
        from_dt=from_dt,
        to_dt=to_dt,
        page=page,
        per_page=per_page,
    )

    return jsonify(
        {
            "items": [
                alert_service.serialize_alert(alert) for alert in pagination.items
            ],
            "page": pagination.page,
            "per_page": pagination.per_page,
            "total": pagination.total,
            "pages": pagination.pages,
            "unresolved_count": alert_service.unresolved_count(),
            "lanes": alert_service.lane_options(),
        }
    )


@bp.get("/summary")
@require_auth
def alert_summary():
    return jsonify(alert_service.alert_summary())


@bp.post("/<int:alert_id>/resolve")
@require_auth
def resolve_alert(alert_id):
    alert = alert_service.get_alert(alert_id)
    if alert is None:
        return _error("Alert not found.", "ALERT_NOT_FOUND", 404)

    alert, changed = alert_service.resolve_alert(alert, g.current_user)

    if changed:
        current_app.logger.info(
            "audit: road violation alert %s resolved by '%s' (ip=%s)",
            alert.id,
            g.current_user.username,
            request.remote_addr,
        )

    return jsonify(
        {"alert": alert_service.serialize_alert(alert), "changed": changed}
    )


@bp.post("/test")
@require_auth
def create_test_alert():
    """TEMPORARY: fabricate a road violation alert for UI testing.

    Removed once the real Milesight violation payload is confirmed; the
    production path will be the camera ingest endpoint.
    """
    data = request.get_json(silent=True)
    if data is None:
        data = {}
    if not isinstance(data, dict):
        return _error("Request body must be a JSON object.", "INVALID_PAYLOAD", 400)

    cameras = camera_service.list_cameras()
    camera = cameras[0] if cameras else None

    lane_index = to_int(data.get("lane_index"))
    if lane_index is None or lane_index < 1:
        lane_index = 1

    payload = {
        "event_type": "Road Violation (test)",
        "violation_type": data.get("violation_type") or "Test violation",
        "plate": data.get("plate") or f"TEST {utcnow().strftime('%H%M%S')}",
    }

    alert = alert_service.record_alert(
        camera, payload, event_time=utcnow(), lane_index=lane_index
    )

    current_app.logger.info(
        "temporary test alert %s created by '%s' (ip=%s)",
        alert.id,
        g.current_user.username,
        request.remote_addr,
    )
    return jsonify({"alert": alert_service.serialize_alert(alert)}), 201
