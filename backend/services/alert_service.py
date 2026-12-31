"""Road violation alerts: ingestion, summary, listing and resolution."""

import json

from sqlalchemy import false, func, or_

from extensions import db
from models import Camera, RoadViolationAlert
from services import counting_service, event_service
from utils import clean_str, iso_utc, optional_str, utcnow

# Payload keys that may carry the violation description, best guesses first
# (the real Milesight schema is still unconfirmed).
_VIOLATION_KEYS = ("violation_type", "violation", "violation_name")

# Raw payloads can embed base64 images; keep a bounded copy for schema study.
_MAX_RAW_LENGTH = 20000


def _raw_payload_text(payload):
    try:
        text = json.dumps(payload, ensure_ascii=False)
    except (TypeError, ValueError):
        text = str(payload)
    if len(text) > _MAX_RAW_LENGTH:
        text = text[:_MAX_RAW_LENGTH] + "...(truncated)"
    return text


def _violation_type(payload):
    for key in _VIOLATION_KEYS:
        value = clean_str(payload.get(key), 120)
        if value:
            return value
    return None


def record_alert(camera, payload, event_time=None, lane_index=None):
    """Store a road violation alert from a (possibly partial) payload.

    The real Milesight violation schema is not confirmed yet, so the mapping
    is deliberately tolerant: any JSON object is accepted and the raw payload
    is kept for later refinement.
    """
    if event_time is None:
        event_time = event_service.parse_event_time(
            payload.get("time") or payload.get("time_msec")
        )
    if lane_index is None:
        lane_index = event_service.lane_index_from_payload(payload)

    alert = RoadViolationAlert(
        camera_id=camera.id if camera is not None else None,
        event_time=event_time,
        event_type=clean_str(payload.get("event_type"), 64),
        violation_type=_violation_type(payload),
        plate=optional_str(payload.get("plate") or payload.get("license_plate"), 64),
        lane_index=lane_index,
        lane_name=clean_str(payload.get("custom_lane_name"), 120),
        raw_payload=_raw_payload_text(payload),
    )
    db.session.add(alert)
    db.session.commit()
    return alert


def unresolved_count():
    return (
        db.session.query(func.count(RoadViolationAlert.id))
        .filter(RoadViolationAlert.resolved.is_(False))
        .scalar()
        or 0
    )


def alert_summary():
    """Dashboard card payload: unresolved count plus the newest open alert."""
    latest = (
        RoadViolationAlert.query.filter(RoadViolationAlert.resolved.is_(False))
        .order_by(RoadViolationAlert.id.desc())
        .first()
    )
    return {
        "unresolved_count": int(unresolved_count()),
        "latest": serialize_alert(latest),
    }


def lane_options():
    """Configured dashboard lanes for the Alert History filter dropdown."""
    return counting_service.configured_lanes()


def _lane_conditions(lane):
    """SQL conditions matching a global lane number.

    A global lane maps to one (camera, camera lane index) pair per
    ``CAMERA_x_LANES`` entry; returns None when the number is not configured.
    """
    pairs = [
        (camera_key, index)
        for (camera_key, index), number in counting_service.camera_lane_map().items()
        if number == lane
    ]
    if not pairs:
        return None

    camera_ids = {
        camera.key: camera.id
        for camera in Camera.query.filter(
            Camera.key.in_({key for key, _ in pairs})
        ).all()
    }

    conditions = [
        (RoadViolationAlert.camera_id == camera_ids[camera_key])
        & (RoadViolationAlert.lane_index == index)
        for camera_key, index in pairs
        if camera_key in camera_ids
    ]
    if not conditions:
        return None
    return or_(*conditions)


def paginate_alerts(
    status="all", q=None, lane=None, from_dt=None, to_dt=None, page=1, per_page=20
):
    """Paginate alerts, newest first, with optional filters.

    ``q`` matches the plate (case-insensitive contains); ``lane`` is a global
    dashboard lane number; ``from_dt``/``to_dt`` bound ``received_at``.
    """
    query = RoadViolationAlert.query
    if status == "unresolved":
        query = query.filter(RoadViolationAlert.resolved.is_(False))
    elif status == "resolved":
        query = query.filter(RoadViolationAlert.resolved.is_(True))

    if q:
        query = query.filter(RoadViolationAlert.plate.ilike(f"%{q}%"))
    if from_dt is not None:
        query = query.filter(RoadViolationAlert.received_at >= from_dt)
    if to_dt is not None:
        query = query.filter(RoadViolationAlert.received_at <= to_dt)
    if lane is not None:
        conditions = _lane_conditions(lane)
        if conditions is None:
            query = query.filter(false())
        else:
            query = query.filter(conditions)

    return query.order_by(RoadViolationAlert.id.desc()).paginate(
        page=page, per_page=per_page, error_out=False, max_per_page=100
    )


def get_alert(alert_id):
    return db.session.get(RoadViolationAlert, alert_id)


def resolve_alert(alert, user):
    """Mark an alert resolved. Returns (alert, changed); idempotent."""
    if alert.resolved:
        return alert, False

    alert.resolved = True
    alert.resolved_by = user.username
    alert.resolved_at = utcnow()
    db.session.commit()
    return alert, True


def serialize_alert(alert):
    """API representation of an alert."""
    if alert is None:
        return None

    return {
        "id": alert.id,
        "camera": {"key": alert.camera.key, "name": alert.camera.name}
        if alert.camera
        else None,
        "event_time": alert.event_time.isoformat(timespec="milliseconds")
        if alert.event_time
        else None,
        "received_at": iso_utc(alert.received_at),
        "event_type": alert.event_type,
        "violation_type": alert.violation_type,
        "plate": alert.plate,
        "lane_index": alert.lane_index,
        "lane_name": alert.lane_name,
        "lane_label": event_service.lane_label(
            alert.camera.key if alert.camera else None,
            alert.lane_index,
            alert.lane_name,
        ),
        "resolved": bool(alert.resolved),
        "resolved_by": alert.resolved_by,
        "resolved_at": iso_utc(alert.resolved_at),
    }
