"""Vehicle counting: report ingestion, lane mapping and count aggregation.

Milesight's vehicle-counting HTTP POST delivers periodic window reports:

    {
      "event_type": ..., "time": ..., "full_snapshot": "<base64>",
      "start_counting_time": ..., "end_counting_time": ...,
      "data_list": [
         {"lane_1": "1", "custom_lane_name_1": "...", "total_vehicle_1": "60",
          "car_1": "30", ...},
         ...
         {"lane_total": ..., "total_vehicle_total": ...}
      ]
    }

Lane entries are stored exactly as sent (``lane_index`` 1..N). The global
lane numbering (Lane 1..Lane 5) is derived from the ``CAMERA_x_LANES``
configuration at query time, so history can be re-numbered without touching
stored data. The camera total row (``lane_total``) is ignored; totals are
recomputed from the mapped lanes.
"""

import re
from datetime import datetime, timedelta

from flask import current_app
from sqlalchemy import BigInteger, Integer, cast, func
from sqlalchemy.exc import IntegrityError

from extensions import db
from models import Camera, VehicleCountLaneCount, VehicleCountReport
from services import event_service, image_service
from utils import clean_str, to_int, utcnow

_LANE_KEY_PATTERN = re.compile(r"^lane_(\d+)$")

# Bucket label -> size in seconds (all divide evenly into whole days).
BUCKETS = {
    "1m": 60,
    "5m": 300,
    "15m": 900,
    "30m": 1800,
    "1h": 3600,
    "3h": 10800,
    "6h": 21600,
    "1d": 86400,
    "3d": 259200,
}

# Preset range key -> (span seconds, bucket key).
RANGE_PRESETS = {
    "5m": {"seconds": 300, "bucket": "1m"},
    "1h": {"seconds": 3600, "bucket": "5m"},
    "6h": {"seconds": 21600, "bucket": "15m"},
    "12h": {"seconds": 43200, "bucket": "30m"},
    "1d": {"seconds": 86400, "bucket": "1h"},
    "3d": {"seconds": 259200, "bucket": "3h"},
    "1w": {"seconds": 604800, "bucket": "6h"},
    "1mon": {"seconds": 2592000, "bucket": "1d"},
    "6mon": {"seconds": 15552000, "bucket": "1d"},
    "1y": {"seconds": 31536000, "bucket": "1d"},
}

# Custom range -> bucket choice (first threshold that fits).
_CUSTOM_BUCKET_THRESHOLDS = (
    (600, "1m"),
    (10800, "5m"),
    (32400, "15m"),
    (64800, "30m"),
    (172800, "1h"),
    (432000, "3h"),
    (864000, "6h"),
    (5184000, "1d"),
)

MAX_CUSTOM_RANGE_SECONDS = 5 * 365 * 86400  # 5 years

_EPOCH = datetime(1970, 1, 1)


class CountingPayloadError(Exception):
    """Raised when a counting payload contains no usable lane entries."""


def select_bucket(span_seconds):
    """Pick a bucket size for a custom range."""
    for limit, bucket in _CUSTOM_BUCKET_THRESHOLDS:
        if span_seconds <= limit:
            return bucket
    return "3d"


# ---------------------------------------------------------------------------
# Lane configuration
# ---------------------------------------------------------------------------

def configured_lanes():
    """Ordered global lanes derived from CAMERA_x_LANES: [{lane, name}, ...]."""
    numbers = set()
    for camera in current_app.config.get("CAMERAS", []):
        numbers.update(camera.get("lanes", ()))
    return [{"lane": number, "name": f"Lane {number}"} for number in sorted(numbers)]


def camera_lane_map():
    """Map (camera_key, lane_index) -> global lane number."""
    mapping = {}
    for camera in current_app.config.get("CAMERAS", []):
        for index, lane_number in enumerate(camera.get("lanes", ()), start=1):
            mapping[(camera["key"], index)] = lane_number
    return mapping


# ---------------------------------------------------------------------------
# Ingestion
# ---------------------------------------------------------------------------

def _parse_lanes(payload):
    """Parse the data_list lane entries (skips the camera total row)."""
    lanes = []

    for entry in payload.get("data_list") or ():
        if not isinstance(entry, dict):
            continue

        lane_index = None
        for key in entry:
            match = _LANE_KEY_PATTERN.match(str(key))
            if match:
                lane_index = int(match.group(1))
                break

        if lane_index is None:
            continue  # e.g. the lane_total row

        suffix = f"_{lane_index}"
        counts = {
            field: to_int(entry.get(f"{field}{suffix}")) or 0
            for field in VehicleCountLaneCount.VEHICLE_TYPES
        }
        total = to_int(entry.get(f"total_vehicle{suffix}"))
        if total is None:
            total = sum(counts.values())
        if total < 0:
            total = 0

        lanes.append(
            {
                "lane_index": lane_index,
                "lane_name": clean_str(entry.get(f"custom_lane_name{suffix}"), 120),
                "total_vehicle": total,
                **counts,
            }
        )

    return lanes


def record_count_report(camera, payload):
    """Store a counting report; returns (report, created).

    Re-posts of the same camera counting window are ignored (idempotent), so
    camera retries cannot double-count.
    """
    lanes = _parse_lanes(payload)
    if not lanes:
        raise CountingPayloadError("Counting payload contains no lane entries.")

    report_time = event_service.parse_event_time(payload.get("time")) or utcnow()
    window_start = event_service.parse_event_time(payload.get("start_counting_time"))
    window_end = event_service.parse_event_time(payload.get("end_counting_time")) or report_time

    existing = VehicleCountReport.query.filter_by(
        camera_id=camera.id, window_end=window_end
    ).first()
    if existing is not None:
        return existing, False

    # Warn (without spamming on the always-present empty template rows) when a
    # lane carrying real counts does not map to any configured global lane.
    known_indexes = {
        index
        for (camera_key, index) in camera_lane_map().keys()
        if camera_key == camera.key
    }
    for lane in lanes:
        if lane["lane_index"] not in known_indexes and lane["total_vehicle"] > 0:
            current_app.logger.warning(
                "counting: camera '%s' reported lane %s which is not mapped in "
                "CAMERA_x_LANES; entry ignored in aggregates",
                camera.key,
                lane["lane_index"],
            )

    snapshot_path = image_service.store_image(
        camera.key, payload.get("full_snapshot"), "counting"
    )

    report = VehicleCountReport(
        camera_id=camera.id,
        report_time=report_time,
        window_start=window_start,
        window_end=window_end,
        event_type=clean_str(payload.get("event_type"), 64),
        device_name=clean_str(payload.get("device_name"), 120),
        mac_address=clean_str(payload.get("mac_address"), 32),
        serial_number=clean_str(payload.get("sn"), 64),
        gps_latitude=clean_str(payload.get("gps_latitude"), 32),
        gps_longitude=clean_str(payload.get("gps_longitude"), 32),
        snapshot_path=snapshot_path,
    )
    for lane in lanes:
        report.lanes.append(VehicleCountLaneCount(**lane))

    db.session.add(report)
    try:
        db.session.commit()
    except IntegrityError:
        # Concurrent retry of the same window won the race.
        db.session.rollback()
        image_service.delete_snapshots([snapshot_path])
        existing = VehicleCountReport.query.filter_by(
            camera_id=camera.id, window_end=window_end
        ).first()
        if existing is not None:
            return existing, False
        raise

    return report, True


# ---------------------------------------------------------------------------
# Queries
# ---------------------------------------------------------------------------

def _report_time_column():
    """Effective report timestamp used for windows and buckets."""
    return func.coalesce(VehicleCountReport.window_end, VehicleCountReport.report_time)


def _iso(value):
    return value.isoformat(timespec="seconds") if value else None


def latest_reference_time():
    """Anchor for "today"/relative ranges.

    Uses the newest counting report window; falls back to the newest LPR
    event, then the server clock. This keeps ranges aligned with the data
    that is actually displayed, independent of camera/server clock drift.
    """
    from models import VehicleEvent

    newest_report = db.session.query(
        func.max(func.coalesce(VehicleCountReport.window_end, VehicleCountReport.report_time))
    ).scalar()
    if newest_report is not None:
        return newest_report

    newest_event = db.session.query(func.max(VehicleEvent.event_time)).scalar()
    if newest_event is not None:
        return newest_event

    return utcnow()


def _camera_keys():
    return {camera.id: camera.key for camera in Camera.query.all()}


def current_counts():
    """Per-lane counts for "today" (camera-local, anchored to the data)."""
    reference = latest_reference_time()
    day_start = datetime(reference.year, reference.month, reference.day)
    report_time = _report_time_column()

    rows = (
        db.session.query(
            VehicleCountReport.camera_id,
            VehicleCountLaneCount.lane_index,
            func.sum(VehicleCountLaneCount.total_vehicle),
        )
        .join(
            VehicleCountLaneCount,
            VehicleCountLaneCount.report_id == VehicleCountReport.id,
        )
        .filter(report_time >= day_start, report_time <= reference)
        .group_by(VehicleCountReport.camera_id, VehicleCountLaneCount.lane_index)
        .all()
    )

    lane_map = camera_lane_map()
    camera_keys = _camera_keys()
    counts = {lane["lane"]: 0 for lane in configured_lanes()}
    unmapped = 0
    for camera_id, lane_index, lane_total in rows:
        global_lane = lane_map.get((camera_keys.get(camera_id), lane_index))
        if global_lane is None or global_lane not in counts:
            unmapped += 1
            continue
        counts[global_lane] += int(lane_total or 0)

    if unmapped:
        current_app.logger.warning(
            "counting: %s lane group(s) in today's window did not match the "
            "configured lanes",
            unmapped,
        )

    lanes = [
        {"lane": lane["lane"], "name": lane["name"], "count": counts.get(lane["lane"], 0)}
        for lane in configured_lanes()
    ]

    return {
        "reference_time": _iso(reference),
        "period": {"from": _iso(day_start), "to": _iso(reference), "label": "Today"},
        "lanes": lanes,
        "total": sum(lane["count"] for lane in lanes),
    }


def _bucket_index_expression(column, size_seconds):
    """Dialect-aware floor(epoch / size) expression (UTC-naive arithmetic).

    Stored timestamps are naive camera-local wall times; treating them as
    epoch seconds keeps bucket boundaries aligned with wall-clock boundaries.
    """
    dialect = db.session.get_bind().dialect.name
    if dialect == "sqlite":
        return cast(func.strftime("%s", column), Integer) / size_seconds
    return cast(func.floor(func.extract("epoch", column) / size_seconds), BigInteger)


def history_counts(from_dt, to_dt, bucket_key):
    """Per-lane count series over [from, to] in the given bucket size."""
    size = BUCKETS[bucket_key]
    report_time = _report_time_column()
    bucket_expr = _bucket_index_expression(report_time, size)

    rows = (
        db.session.query(
            bucket_expr.label("bucket_index"),
            VehicleCountReport.camera_id,
            VehicleCountLaneCount.lane_index,
            func.sum(VehicleCountLaneCount.total_vehicle),
        )
        .join(
            VehicleCountLaneCount,
            VehicleCountLaneCount.report_id == VehicleCountReport.id,
        )
        .filter(report_time >= from_dt, report_time <= to_dt)
        .group_by(bucket_expr, VehicleCountReport.camera_id, VehicleCountLaneCount.lane_index)
        .all()
    )

    first_index = int((from_dt - _EPOCH).total_seconds() // size)
    last_index = int((to_dt - _EPOCH).total_seconds() // size)
    bucket_starts = [
        _EPOCH + timedelta(seconds=index * size)
        for index in range(first_index, last_index + 1)
    ]
    position_by_index = {
        index: position for position, index in enumerate(range(first_index, last_index + 1))
    }

    lanes_config = configured_lanes()
    lane_map = camera_lane_map()
    camera_keys = _camera_keys()
    lane_values = {lane["lane"]: [0] * len(bucket_starts) for lane in lanes_config}

    for bucket_value, camera_id, lane_index, lane_total in rows:
        position = position_by_index.get(int(bucket_value))
        if position is None:
            continue
        global_lane = lane_map.get((camera_keys.get(camera_id), lane_index))
        if global_lane not in lane_values:
            continue
        lane_values[global_lane][position] += int(lane_total or 0)

    # The range is inclusive of `to`; when `to` sits exactly on a bucket
    # boundary and that final bucket is empty (typical for aligned report
    # times), drop it so the chart does not end with a dead bar.
    to_epoch_seconds = int((to_dt - _EPOCH).total_seconds())
    if len(bucket_starts) > 1 and to_epoch_seconds % size == 0:
        last_position = len(bucket_starts) - 1
        if not any(values[last_position] for values in lane_values.values()):
            bucket_starts.pop()
            for values in lane_values.values():
                values.pop()

    lanes = [
        {
            "lane": lane["lane"],
            "name": lane["name"],
            "data": lane_values[lane["lane"]],
            "total": sum(lane_values[lane["lane"]]),
        }
        for lane in lanes_config
    ]
    total_data = [
        sum(lane["data"][position] for lane in lanes)
        for position in range(len(bucket_starts))
    ]

    return {
        "bucket": bucket_key,
        "from": _iso(from_dt),
        "to": _iso(to_dt),
        "buckets": [_iso(bucket) for bucket in bucket_starts],
        "lanes": lanes,
        "total_data": total_data,
        "lane_totals": [
            {"lane": lane["lane"], "name": lane["name"], "count": lane["total"]}
            for lane in lanes
        ],
        "grand_total": sum(lane["total"] for lane in lanes),
        "has_data": bool(rows),
    }
