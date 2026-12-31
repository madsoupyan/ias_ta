"""Traffic event ingestion, querying and serialization."""

from datetime import datetime

from flask import current_app

from extensions import db
from models import VehicleEvent
from services import image_service
from utils import clean_str, iso_utc, optional_str, to_int

_TIME_FORMATS = ("%Y-%m-%d %H:%M:%S.%f", "%Y-%m-%d %H:%M:%S")


def parse_event_time(value):
    """Parse the camera time string; returns naive local datetime or None."""
    text = (value or "").strip()
    if not text:
        return None

    for fmt in _TIME_FORMATS:
        try:
            return datetime.strptime(text, fmt)
        except ValueError:
            continue

    try:
        parsed = datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError:
        return None
    return parsed.replace(tzinfo=None)


def _event_order(query):
    return query.order_by(
        VehicleEvent.event_time.desc().nullslast(),
        VehicleEvent.id.desc(),
    )


def lane_index_from_payload(payload):
    """Lane index from the real-time payload keys ("lane_no." and variants)."""
    for key in ("lane_no.", "lane_no", "lane_number.", "lane_number"):
        value = payload.get(key)
        if value not in (None, ""):
            index = to_int(value)
            return index if index is not None and index >= 1 else None
    return None


def lane_label(camera_key, lane_index, lane_name):
    """Dashboard lane label ("Lane 3") for a camera lane, or a raw fallback.

    The camera's lane position is mapped through CAMERA_x_LANES so the history
    matches the counting card's numbering; unmapped lanes fall back to the
    camera's own name, then to the raw index. Shared by events and alerts.
    """
    if lane_index is None and not lane_name:
        return None

    if camera_key and lane_index:
        for camera in current_app.config.get("CAMERAS", []):
            if camera.get("key") != camera_key:
                continue
            lanes = camera.get("lanes", ())
            if 1 <= lane_index <= len(lanes):
                return f"Lane {lanes[lane_index - 1]}"

    if lane_name:
        return lane_name
    if lane_index:
        return f"Lane {lane_index}"
    return None


def _lane_label(event):
    """lane_label() for a VehicleEvent."""
    return lane_label(
        event.camera.key if event.camera else None, event.lane_index, event.lane_name
    )


def record_event(camera, payload):
    """Persist an ingested camera event plus its snapshots; returns (event, created).

    A malformed payload should never reach this function (validated in the
    route), but individual fields are still normalized defensively. Milesight
    cameras retransmit buffered records whose acknowledgement was lost, so a
    payload matching an already-stored (camera, timestamp) pair is ignored
    instead of duplicated.
    """
    stamp = clean_str(payload.get("time_msec") or payload.get("time"), 40)

    if stamp:
        existing = VehicleEvent.query.filter_by(
            camera_id=camera.id, time_msec=stamp
        ).first()
        if existing is not None:
            return existing, False

    event = VehicleEvent(
        camera_id=camera.id,
        event_time=parse_event_time(payload.get("time") or payload.get("time_msec")),
        time_msec=stamp,
        device=optional_str(payload.get("device") or payload.get("device_name"), 120),
        # Legacy LPR uses "plate"; the Regular (ANPR) format uses
        # "license_plate". "-" placeholders are normalized away.
        plate=optional_str(payload.get("plate") or payload.get("license_plate"), 64),
        plate_type=optional_str(payload.get("type") or payload.get("plate_type"), 64),
        speed=optional_str(payload.get("speed"), 32),
        direction=optional_str(payload.get("direction"), 64),
        detection_region=clean_str(payload.get("detection_region"), 64),
        region=clean_str(payload.get("region"), 120),
        lane_index=lane_index_from_payload(payload),
        lane_name=clean_str(payload.get("custom_lane_name"), 120),
        resolution_width=to_int(payload.get("resolution_width")),
        resolution_height=to_int(payload.get("resolution_height")),
        coordinate_x1=to_int(payload.get("coordinate_x1")),
        coordinate_y1=to_int(payload.get("coordinate_y1")),
        coordinate_x2=to_int(payload.get("coordinate_x2")),
        coordinate_y2=to_int(payload.get("coordinate_y2")),
        confidence=optional_str(
            payload.get("confidence") or payload.get("plate_confidence"), 32
        ),
        plate_color=optional_str(payload.get("plate_color"), 64),
        vehicle_type=optional_str(payload.get("vehicle_type"), 64),
        vehicle_color=optional_str(payload.get("vehicle_color"), 64),
        vehicle_brand=optional_str(
            payload.get("Vehicle Brand") or payload.get("vehicle_brand"), 120
        ),
    )

    stored_images = image_service.store_event_images(camera.key, payload)
    event.plate_image_path = stored_images.get(image_service.IMAGE_KIND_PLATE)
    event.full_image_path = stored_images.get(image_service.IMAGE_KIND_FULL)

    try:
        db.session.add(event)
        db.session.commit()
    except Exception:
        db.session.rollback()
        image_service.delete_snapshots(stored_images.values())
        raise

    return event, True


def get_latest_event(camera):
    return _event_order(VehicleEvent.query.filter_by(camera_id=camera.id)).first()


def paginate_events(camera, page, per_page):
    """Paginate events for a camera, newest first."""
    query = _event_order(VehicleEvent.query.filter_by(camera_id=camera.id))
    return query.paginate(page=page, per_page=per_page, error_out=False, max_per_page=100)


def serialize_event(event):
    """API representation of an event (image URLs are auth-guarded routes)."""
    if event is None:
        return None

    return {
        "id": event.id,
        "camera_key": event.camera.key if event.camera else None,
        "plate": event.plate,
        "plate_type": event.plate_type,
        "plate_color": event.plate_color,
        "vehicle_type": event.vehicle_type,
        "vehicle_color": event.vehicle_color,
        "vehicle_brand": event.vehicle_brand,
        "speed": event.speed,
        "direction": event.direction,
        "lane_index": event.lane_index,
        "lane_name": event.lane_name,
        "lane_label": _lane_label(event),
        "event_time": event.event_time.isoformat(timespec="milliseconds")
        if event.event_time
        else None,
        "time_msec": event.time_msec,
        "received_at": iso_utc(event.received_at),
        "has_plate_image": bool(event.plate_image_path),
        "has_full_image": bool(event.full_image_path),
        "plate_image_url": f"/api/events/{event.id}/image/plate"
        if event.plate_image_path
        else None,
        "full_image_url": f"/api/events/{event.id}/image/full"
        if event.full_image_path
        else None,
    }
