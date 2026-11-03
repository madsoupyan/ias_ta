"""Camera ingest endpoints.

Each camera posts JSON to

    POST /api/ingest/<camera-key>/<camera-secret>

The payload shape is auto-detected:

* a body containing a non-empty ``data_list`` is a Milesight **vehicle
  counting report** (periodic lane counts), and
* a body with ``plate``/``time`` is a regular **LPR detection event**.

A dedicated alias (``/api/ingest/counting/<camera-key>/<secret>``) is also
available for camera firmware that has a separate "vehicle counting" HTTP
POST setting.

The secret is configured per camera via environment variables and compared
in constant time.
"""

import hmac

from flask import Blueprint, current_app, jsonify, request

from services import camera_service, counting_service, event_service

bp = Blueprint("ingest", __name__, url_prefix="/api/ingest")


def _error(message, code, status):
    response = jsonify({"code": code, "message": message})
    response.status_code = status
    return response


def _looks_like_counting_payload(payload):
    return "data_list" in payload and isinstance(payload.get("data_list"), list)


@bp.post("/counting/<camera_key>/<secret>")
@bp.post("/<camera_key>/<secret>")
def ingest(camera_key, secret):
    camera_key = (camera_key or "").strip().lower()
    camera = camera_service.find_camera(camera_key, active_only=True)
    expected_secret = camera_service.camera_secrets().get(camera_key)

    if camera is None or expected_secret is None:
        return _error("Unknown camera.", "UNKNOWN_CAMERA", 404)

    if not hmac.compare_digest(secret or "", expected_secret):
        current_app.logger.warning("Rejected ingest for '%s': bad secret", camera_key)
        return _error("Invalid camera secret.", "INVALID_CAMERA_SECRET", 401)

    if not request.is_json:
        return _error("Content-Type must be application/json.", "UNSUPPORTED_MEDIA_TYPE", 415)

    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return _error("Request body must be a JSON object.", "INVALID_PAYLOAD", 400)

    # --- Milesight vehicle counting report ---------------------------------
    if _looks_like_counting_payload(payload):
        try:
            report, created = counting_service.record_count_report(camera, payload)
        except counting_service.CountingPayloadError as error:
            return _error(str(error), "INVALID_COUNTING_PAYLOAD", 400)

        if created:
            current_app.logger.info(
                "Ingested counting report %s for '%s' (window end %s)",
                report.id,
                camera_key,
                report.window_end,
            )
        return jsonify(
            {"status": "ok", "report_id": report.id, "duplicate": not created}
        )

    # --- LPR detection event ------------------------------------------------
    if not payload.get("time") and not payload.get("plate"):
        return _error(
            "Payload must contain at least a 'time' or 'plate' field.",
            "MISSING_FIELDS",
            400,
        )

    event = event_service.record_event(camera, payload)
    current_app.logger.info(
        "Ingested event %s for '%s' (plate=%s)", event.id, camera_key, event.plate
    )
    return jsonify({"status": "ok", "event_id": event.id})
