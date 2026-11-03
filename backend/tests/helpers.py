"""Test helpers shared across the suite."""

import base64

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
