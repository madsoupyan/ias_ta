"""Vehicle counting aggregates for the dashboard cards."""

from datetime import timedelta

from flask import Blueprint, jsonify, request

from middleware.auth import require_auth
from services import counting_service
from services.event_service import parse_event_time

bp = Blueprint("counts", __name__, url_prefix="/api/counts")


def _error(message, code, status):
    response = jsonify({"code": code, "message": message})
    response.status_code = status
    return response


@bp.get("/current")
@require_auth
def current_counts():
    return jsonify(counting_service.current_counts())


@bp.get("/history")
@require_auth
def history_counts():
    range_key = (request.args.get("range") or "").strip()

    if range_key:
        preset = counting_service.RANGE_PRESETS.get(range_key)
        if preset is None:
            return _error(
                f"Unknown range '{range_key}'.",
                "INVALID_RANGE",
                400,
            )

        reference = counting_service.latest_reference_time()
        to_dt = reference
        from_dt = reference - timedelta(seconds=preset["seconds"])
        bucket_key = preset["bucket"]
    else:
        from_dt = parse_event_time(request.args.get("from"))
        to_dt = parse_event_time(request.args.get("to"))

        if from_dt is None or to_dt is None:
            return _error(
                "Provide either a 'range' preset or both 'from' and 'to' timestamps.",
                "INVALID_RANGE",
                400,
            )
        if from_dt >= to_dt:
            return _error("'from' must be before 'to'.", "INVALID_RANGE", 400)

        span_seconds = (to_dt - from_dt).total_seconds()
        if span_seconds > counting_service.MAX_CUSTOM_RANGE_SECONDS:
            return _error(
                "Custom range is limited to 5 years.", "RANGE_TOO_LARGE", 400
            )
        bucket_key = counting_service.select_bucket(span_seconds)

    return jsonify(counting_service.history_counts(from_dt, to_dt, bucket_key))
