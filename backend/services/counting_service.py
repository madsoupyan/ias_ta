"""Vehicle counting: report ingestion, lane mapping and count aggregation.

Milesight sends vehicle-counting data in two shapes:

**Windowed reports** (periodic upload, per the camera UI template)::

    {
      "event_type": ..., "time": ...,
      "start_counting_time": ..., "end_counting_time": ...,
      "data_list": [
         {"lane_1": "1", "custom_lane_name_1": "...", "total_vehicle_1": "60", ...},
         {"lane_total": ..., "total_vehicle_total": ...}
      ]
    }

**Real-time samples** (one flat payload per lane)::

    {
      "event_type": "Vehicle Counting", "time": ...,
      "lane_no.": "1", "custom_lane_name": "Lane1",
      "total_vehicle": "9780", "car": "3067", ...,
      "full_snapshot": "<base64>"
    }

The real-time counters are **cumulative** (the camera resets them at midnight).
To keep ``total_vehicle`` meaningful ("counts for this interval") regardless of
the camera's reset policy, cumulative samples are normalized at ingest into
deltas against the previous sample of the same camera + lane; a value drop is
treated as a reset and contributes the full new value. Unchanged counter sets
are skipped entirely.

Lane entries are stored with the ``lane_index`` exactly as sent (``lane_1`` /
``lane_no.`` -> 1). The global lane numbering (Lane 1..Lane 5) is derived from
the ``CAMERA_x_LANES`` configuration at query time, so history can be
re-numbered without touching stored data. The camera total row
(``lane_total``) is ignored; totals are recomputed from the mapped lanes.
"""

import json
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
# Flat real-time samples key the lane without a numeric suffix.
_FLAT_LANE_KEYS = ("lane_no.", "lane_no", "lane_number.", "lane_number")

# Keys that identify an event payload (Regular/ANPR or legacy LPR). The
# Regular format includes a ``data_list`` of rule metadata, so that key alone
# must never be treated as a counting marker.
_EVENT_MARKER_KEYS = frozenset(
    {
        "license_plate",
        "plate",
        "plate_image",
        "license_plate_snapshot",
        "vehicle_snapshot",
        "vehicle_type",
        "plate_type",
    }
)

_COUNT_TYPE_PREFIX = "count_type_"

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

def _lane_index_from_entry(entry):
    """Lane index from either firmware shape ("lane_1" or "lane_no.")."""
    if not isinstance(entry, dict):
        return None

    for key in entry:
        match = _LANE_KEY_PATTERN.match(str(key))
        if match:
            return int(match.group(1))

    for key in _FLAT_LANE_KEYS:
        if key in entry:
            index = to_int(entry.get(key))
            if index is not None and index >= 1:
                return index

    return None


def _has_counter_keys(mapping):
    """True when a mapping carries vehicle-counting counters."""
    if not isinstance(mapping, dict):
        return False
    if "total_vehicle" in mapping:
        return True
    if any(str(key).startswith(_COUNT_TYPE_PREFIX) for key in mapping):
        return True
    if _lane_index_from_entry(mapping) is not None and any(
        field in mapping for field in VehicleCountLaneCount.VEHICLE_TYPES
    ):
        return True
    return False


def is_counting_payload(payload):
    """Decide whether a JSON body is a vehicle-counting payload.

    Distinguishes counting from event payloads, including the Regular (ANPR)
    format whose ``data_list`` only contains rule metadata (no counters).
    """
    if not isinstance(payload, dict):
        return False

    if _EVENT_MARKER_KEYS & set(str(key) for key in payload):
        return False

    if _has_counter_keys(payload):
        return True

    if "counting" in str(payload.get("event_type") or "").lower():
        return True

    data_list = payload.get("data_list")
    if isinstance(data_list, list):
        return any(_has_counter_keys(entry) for entry in data_list)

    return False


def _entry_to_lane(entry, lane_index):
    """Build a lane dict from a suffixed template or flat sample entry."""
    suffix = f"_{lane_index}"

    def pick(*keys):
        for key in keys:
            value = entry.get(key)
            if value not in (None, ""):
                return value
        return None

    counts = {
        field: to_int(pick(f"{field}{suffix}", field)) or 0
        for field in VehicleCountLaneCount.VEHICLE_TYPES
    }

    total = to_int(pick(f"total_vehicle{suffix}", "total_vehicle"))
    if total is None:
        total = sum(counts.values())
    if total < 0:
        total = 0

    return {
        "lane_index": lane_index,
        "lane_name": clean_str(
            pick(f"custom_lane_name{suffix}", "custom_lane_name"), 120
        ),
        "total_vehicle": total,
        **counts,
    }


def _parse_lanes(payload):
    """Extract lane entries from either counting payload shape.

    * windowed/merged reports: a ``data_list`` of per-lane entries (suffixed
      ``lane_1``/``total_vehicle_1`` keys, or flat keys);
    * real-time samples: the body itself is a single lane entry.
    """
    entries = []

    data_list = payload.get("data_list")
    if isinstance(data_list, list):
        entries.extend(entry for entry in data_list if isinstance(entry, dict))

    if _lane_index_from_entry(payload) is not None:
        entries.append(payload)

    lanes_by_index = {}
    for entry in entries:
        lane_index = _lane_index_from_entry(entry)
        if lane_index is None:
            continue  # e.g. the lane_total row
        lanes_by_index[lane_index] = _entry_to_lane(entry, lane_index)

    return list(lanes_by_index.values())


def _previous_lane_count(camera_id, lane_index, before_time):
    """Newest stored lane row for this camera + lane before ``before_time``."""
    return (
        db.session.query(VehicleCountLaneCount)
        .join(
            VehicleCountReport,
            VehicleCountLaneCount.report_id == VehicleCountReport.id,
        )
        .filter(
            VehicleCountReport.camera_id == camera_id,
            VehicleCountLaneCount.lane_index == lane_index,
            VehicleCountReport.window_end < before_time,
        )
        .order_by(VehicleCountReport.window_end.desc())
        .first()
    )


def _next_lane_count(camera_id, lane_index, after_time):
    """Oldest stored lane row for this camera + lane after ``after_time``."""
    return (
        db.session.query(VehicleCountLaneCount)
        .join(
            VehicleCountReport,
            VehicleCountLaneCount.report_id == VehicleCountReport.id,
        )
        .filter(
            VehicleCountReport.camera_id == camera_id,
            VehicleCountLaneCount.lane_index == lane_index,
            VehicleCountReport.window_end > after_time,
        )
        .order_by(VehicleCountReport.window_end.asc())
        .first()
    )


def _latest_report(camera_id, before_time):
    """Newest stored counting report for this camera before ``before_time``."""
    return (
        db.session.query(VehicleCountReport)
        .filter(
            VehicleCountReport.camera_id == camera_id,
            VehicleCountReport.window_end < before_time,
        )
        .order_by(VehicleCountReport.window_end.desc())
        .first()
    )


def _raw_counters(row):
    """Raw counter dict of a previous cumulative lane row (or None)."""
    if row is None or not row.raw_counts:
        return None
    try:
        parsed = json.loads(row.raw_counts)
    except (TypeError, ValueError):
        return None
    return parsed if isinstance(parsed, dict) else None


def _counter_delta(current, previous):
    """Positive delta between two odometer readings (a drop = camera reset)."""
    current_value = max(int(current or 0), 0)
    if previous is None:
        return current_value
    previous_value = max(int(previous or 0), 0)
    if current_value < previous_value:
        return current_value
    return current_value - previous_value


_COUNTER_FIELDS = ("total_vehicle",) + VehicleCountLaneCount.VEHICLE_TYPES


def _renormalize_next_sample(camera_id, lane_index, sample_time, inserted_raw):
    """Re-split the deltas of the sample that follows a backfilled one.

    Retransmitted (older) cumulative samples can arrive after newer ones;
    inserting one changes the delta baseline of the immediately following
    stored sample, so its per-interval deltas are recomputed from the raw
    odometer readings (samples further along compare consecutive raw readings
    and are unaffected).
    """
    next_row = _next_lane_count(camera_id, lane_index, sample_time)
    if next_row is None:
        return

    next_raw = _raw_counters(next_row)
    if next_raw is None:
        return  # window-mode row: no raw odometer reading to re-split against

    for field in _COUNTER_FIELDS:
        setattr(
            next_row,
            field,
            _counter_delta(next_raw.get(field), inserted_raw.get(field)),
        )


def _normalize_cumulative_lanes(camera, lanes, sample_time):
    """Convert cumulative samples into per-interval delta lanes.

    Lanes whose counters are identical to the previous sample are dropped
    (they carry no information and would only grow the table).
    """
    normalized = []

    for lane in lanes:
        previous_row = _previous_lane_count(camera.id, lane["lane_index"], sample_time)
        previous_raw = _raw_counters(previous_row)
        current_raw = {field: lane[field] for field in _COUNTER_FIELDS}

        if previous_raw is not None and all(
            current_raw[field] == previous_raw.get(field) for field in _COUNTER_FIELDS
        ):
            continue  # unchanged since the previous sample

        deltas = {
            field: _counter_delta(
                current_raw[field], (previous_raw or {}).get(field)
            )
            for field in _COUNTER_FIELDS
        }

        normalized.append(
            {
                "lane_index": lane["lane_index"],
                "lane_name": lane["lane_name"],
                "raw_total": lane["total_vehicle"],
                "raw_counts": json.dumps(current_raw),
                **deltas,
            }
        )

    return normalized


def record_count_report(camera, payload):
    """Store a counting report; returns (report, created).

    Windowed reports store the counts as sent. Cumulative real-time samples
    are normalized into per-interval deltas (see module docstring). Re-posts
    of the same sample time and unchanged counter sets are ignored, so camera
    retries cannot double-count.
    """
    lanes = _parse_lanes(payload)
    if not lanes:
        raise CountingPayloadError("Counting payload contains no lane entries.")

    report_time = event_service.parse_event_time(payload.get("time")) or utcnow()
    window_start = event_service.parse_event_time(payload.get("start_counting_time"))
    window_end = event_service.parse_event_time(payload.get("end_counting_time"))
    cumulative = window_start is None and window_end is None
    sample_time = window_end or report_time

    existing = VehicleCountReport.query.filter_by(
        camera_id=camera.id, window_end=sample_time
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

    renormalize_targets = []
    count_mode = "window"
    if cumulative:
        count_mode = "cumulative"
        normalized = _normalize_cumulative_lanes(camera, lanes, sample_time)
        if not normalized:
            previous = _latest_report(camera.id, sample_time)
            if previous is not None:
                return previous, False  # counters unchanged: nothing to store
        # A backfilled sample changes the delta baseline of the sample that
        # follows it, so that neighbour is re-split after this commit.
        renormalize_targets = [
            (lane["lane_index"], json.loads(lane["raw_counts"]))
            for lane in normalized
        ]
        lanes = normalized or lanes

    snapshot_path = None
    if current_app.config.get("COUNTING_STORE_SNAPSHOTS"):
        snapshot_path = image_service.store_image(
            camera.key, payload.get("full_snapshot"), "counting"
        )

    report = VehicleCountReport(
        camera_id=camera.id,
        report_time=report_time,
        window_start=window_start,
        window_end=sample_time,
        count_mode=count_mode,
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
            camera_id=camera.id, window_end=sample_time
        ).first()
        if existing is not None:
            return existing, False
        raise

    for lane_index, inserted_raw in renormalize_targets:
        _renormalize_next_sample(camera.id, lane_index, sample_time, inserted_raw)
    if renormalize_targets:
        db.session.commit()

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
    """Per-lane and per-vehicle-type count series over [from, to] in the given bucket size."""
    size = BUCKETS[bucket_key]
    report_time = _report_time_column()
    bucket_expr = _bucket_index_expression(report_time, size)

    vtype_keys = VehicleCountLaneCount.VEHICLE_TYPES
    vtype_sums = [func.sum(getattr(VehicleCountLaneCount, vt)).label(f"{vt}_total") for vt in vtype_keys]

    rows = (
        db.session.query(
            bucket_expr.label("bucket_index"),
            VehicleCountReport.camera_id,
            VehicleCountLaneCount.lane_index,
            func.sum(VehicleCountLaneCount.total_vehicle),
            *vtype_sums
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
    vtype_values = {vt: [0] * len(bucket_starts) for vt in vtype_keys}
    vtype_lane_values = {vt: {lane["lane"]: [0] * len(bucket_starts) for lane in lanes_config} for vt in vtype_keys}

    for row in rows:
        bucket_value = row[0]
        camera_id = row[1]
        lane_index = row[2]
        lane_total = row[3]
        
        position = position_by_index.get(int(bucket_value))
        if position is None:
            continue
        global_lane = lane_map.get((camera_keys.get(camera_id), lane_index))
        if global_lane not in lane_values:
            continue
            
        lane_values[global_lane][position] += int(lane_total or 0)

        for idx, vt in enumerate(vtype_keys):
            vt_val = int(row[4 + idx] or 0)
            vtype_values[vt][position] += vt_val
            vtype_lane_values[vt][global_lane][position] += vt_val

    to_epoch_seconds = int((to_dt - _EPOCH).total_seconds())
    if len(bucket_starts) > 1 and to_epoch_seconds % size == 0:
        last_position = len(bucket_starts) - 1
        if not any(values[last_position] for values in lane_values.values()):
            bucket_starts.pop()
            for values in lane_values.values():
                values.pop()
            for vt in vtype_keys:
                for lane_l in vtype_lane_values[vt]:
                    vtype_lane_values[vt][lane_l].pop()
                vtype_values[vt].pop()

    lanes = [
        {
            "lane": lane["lane"],
            "name": lane["name"],
            "data": lane_values[lane["lane"]],
            "total": sum(lane_values[lane["lane"]]),
            "vehicle_types": {vt: vtype_lane_values[vt][lane["lane"]] for vt in vtype_keys}
        }
        for lane in lanes_config
    ]
    
    total_data = [
        sum(lane["data"][position] for lane in lanes)
        for position in range(len(bucket_starts))
    ]

    vehicle_types_payload = [
        {
            "key": vt,
            "name": vt.replace("_", " ").title(),
            "data": vtype_values[vt],
            "total": sum(vtype_values[vt])
        }
        for vt in vtype_keys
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
        "vehicle_types": vehicle_types_payload,
    }
