"""Test helpers shared across the suite."""

import base64

from models import VehicleCountLaneCount

# A tiny byte string that starts with the JPEG magic bytes; good enough for
# storage-layer validation without shipping a real photo in the repo.
FAKE_JPEG_BYTES = b"\xff\xd8\xff\xe0" + b"ias-traffic-test-image"
FAKE_JPEG_BASE64 = base64.b64encode(FAKE_JPEG_BYTES).decode("ascii")

CAMERA_1_INGEST_URL = "/api/ingest/camera-1/test-secret-camera-1"
CAMERA_2_INGEST_URL = "/api/ingest/camera-2/test-secret-camera-2"


def auth_headers(token):
    return {"Authorization": f"Bearer {token}"}


def sample_payload(plate="S1994", event_time="2026-11-01 18:14:16.590"):
    """A payload shaped like the Milesight TrafficX HTTP POST body."""
    return {
        "device": "Network Camera",
        "time": event_time,
        "time_msec": event_time,
        "plate": plate,
        "type": "Visitor",
        "speed": "-",
        "direction": "Away",
        "detection_region": "1",
        "region": "",
        "resolution_width": "1920",
        "resolution_height": "1080",
        "coordinate_x1": "206",
        "coordinate_y1": "803",
        "coordinate_x2": "269",
        "coordinate_y2": "853",
        "confidence": "-",
        "plate_color": "Black",
        "vehicle_type": "SUV",
        "vehicle_color": "Black",
        "Vehicle Brand": "Bugatti",
        "plate_image": FAKE_JPEG_BASE64,
        "full_image": FAKE_JPEG_BASE64,
    }


def sample_regular_payload(
    plate="BPK1131B",
    event_time="2026-11-03 11:14:57.892",
    lane_no="1",
    vehicle_type="Car",
):
    """A payload shaped like the camera's Regular (ANPR) HTTP POST body.

    Mirrors the real capture: different field names than the legacy LPR body
    (``license_plate``/``license_plate_snapshot``/...), plus a ``data_list``
    that only carries rule metadata.
    """
    return {
        "event_type": "Regular",
        "device_name": "Traffic Sensing Camera",
        "gps": "3°4'26.97\"N,101°45'36.70\"E",
        "gps_latitude": "3.074158",
        "gps_longitude": "101.760194",
        "mac_address": "1c:c3:16:55:e0:7f",
        "sn": "EM86V132614001725",
        "time": event_time,
        "lane_no.": lane_no,
        "custom_lane_name": f"Lane{lane_no}",
        "license_plate": plate,
        "plate_confidence": "0.28",
        "country_region": "-",
        "plate_type": "Visitor",
        "plate_color": "-",
        "vehicle_type": vehicle_type,
        "vehicle_color": "-",
        "vehicle_brand": "Chevrolet",
        "direction": "Approach",
        "alarm_type": "-",
        "speed_threshold": "-",
        "speed": "-",
        "data_list": [
            {
                "detection_trigger": "Always",
                "alarm_input_no.": "-",
                "attributes_rule": "-",
            }
        ],
        "resolution_width": "2464",
        "resolution_height": "2056",
        "coordinate_x1": "982",
        "coordinate_y1": "1252",
        "coordinate_x2": "1094",
        "coordinate_y2": "1330",
        "vehicle_tracking_box_x1": "678",
        "vehicle_tracking_box_y1": "786",
        "vehicle_tracking_box_x2": "1284",
        "vehicle_tracking_box_y2": "1420",
        "license_plate_snapshot": FAKE_JPEG_BASE64,
        "vehicle_snapshot": "-",
        "full_snapshot": FAKE_JPEG_BASE64,
    }


def sample_counting_sample_payload(
    lane_no="1",
    total=100,
    event_time="2026-11-03 11:36:38.976",
    vehicle_type_counts=None,
):
    """A payload shaped like the camera's flat real-time counting sample.

    Counters are cumulative (the camera resets them at midnight). By default
    all vehicles are reported as cars; pass ``vehicle_type_counts`` to
    override individual type counters.
    """
    counts = {field: 0 for field in VehicleCountLaneCount.VEHICLE_TYPES}
    counts["car"] = total
    if vehicle_type_counts:
        counts.update(vehicle_type_counts)

    return {
        "event_type": "Vehicle Counting",
        "device_name": "Traffic Sensing Camera",
        "gps": "3°4'26.97\"N,101°45'36.70\"E",
        "gps_latitude": "3.074158",
        "gps_longitude": "101.760194",
        "mac_address": "1c:c3:16:55:e0:7f",
        "sn": "EM86V132614001725",
        "time": event_time,
        "lane_no.": str(lane_no),
        "custom_lane_name": f"Lane{lane_no}",
        "total_vehicle": str(total),
        "count_type_car": str(counts["car"]),
        "count_type_motorcycle": str(counts["motorbike"]),
        "count_type_non_motor": "0",
        "count_type_small_vehicle": str(counts["car"]),
        "count_type_medium_vehicle": "0",
        "count_type_large_vehicle": "0",
        **{field: str(value) for field, value in counts.items()},
        "full_snapshot": "-",
    }


def sample_counting_payload(
    end_time="2026-11-02 10:00:00",
    lane_counts=(12, 8, 5),
    event_type="vehicle_counting",
):
    """A payload shaped like the Milesight vehicle-counting HTTP POST body."""
    from datetime import datetime, timedelta

    end = datetime.strptime(end_time, "%Y-%m-%d %H:%M:%S")
    start = end - timedelta(hours=1)
    time_format = "%Y-%m-%d %H:%M:%S"

    data_list = []
    for index, count in enumerate(lane_counts, start=1):
        entry = {
            f"lane_{index}": str(index),
            f"custom_lane_name_{index}": f"L{index}",
            f"total_vehicle_{index}": str(count),
            f"count_type_car_{index}": str(count),
            f"count_type_motorcycle_{index}": "0",
            f"count_type_non_motor_{index}": "0",
            f"count_type_small_vehicle_{index}": str(count),
            f"count_type_medium_vehicle_{index}": "0",
            f"count_type_large_vehicle_{index}": "0",
            f"car_{index}": str(count),
            f"motorbike_{index}": "0",
            f"bus_{index}": "0",
            f"truck_{index}": "0",
            f"van_{index}": "0",
            f"suv_{index}": "0",
            f"fire_engine_{index}": "0",
            f"ambulance_{index}": "0",
            f"bicycle_{index}": "0",
            f"other_{index}": "0",
        }
        data_list.append(entry)

    totals = sum(lane_counts)
    data_list.append(
        {
            "lane_total": "",
            "total_vehicle_total": str(totals),
            "car_total": str(totals),
            "motorbike_total": "0",
            "bus_total": "0",
            "truck_total": "0",
            "van_total": "0",
            "suv_total": "0",
            "fire_engine_total": "0",
            "ambulance_total": "0",
            "bicycle_total": "0",
            "other_total": "0",
        }
    )

    return {
        "event_type": event_type,
        "device_name": "Network Camera",
        "gps": "",
        "gps_latitude": "",
        "gps_longitude": "",
        "mac_address": "AA:BB:CC:DD:EE:FF",
        "sn": "SN123456",
        "time": end.strftime(time_format),
        "start_counting_time": start.strftime(time_format),
        "end_counting_time": end.strftime(time_format),
        "data_list": data_list,
        "full_snapshot": FAKE_JPEG_BASE64,
    }


CAMERA_1_COUNTING_URL = "/api/ingest/counting/camera-1/test-secret-camera-1"
