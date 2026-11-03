#!/usr/bin/env python3
"""Simulate a Milesight TrafficX camera posting to the ingest endpoint.

Modes:
  lpr       license-plate detection event (default; reads a capture file)
  counting  vehicle counting report (periodic per-lane counts)

Usage:
    # LPR event from the bundled synthetic sample
    python3 scripts/simulate_camera.py \
        --url http://localhost:8080/api/ingest/camera-1/<camera-1-secret>

    # replay your own real capture (kept locally; git-ignored)
    python3 scripts/simulate_camera.py --file "LPR payload.txt" \
        --url http://localhost:8080/api/ingest/camera-1/<camera-1-secret>

    # one counting report for the current hour
    python3 scripts/simulate_camera.py --mode counting \
        --url http://localhost:8080/api/ingest/cam1/<secret>

    # 24 hourly counting reports ending now (great for chart demos)
    python3 scripts/simulate_camera.py --mode counting --repeat 24 --interval 0.1 \
        --url http://localhost:8080/api/ingest/cam1/<secret>

    # a specific window
    python3 scripts/simulate_camera.py --mode counting \
        --window-end "2026-11-03 09:00:00" --lane-counts "20,14,9" \
        --url http://localhost:8080/api/ingest/cam2/<secret>
"""

import argparse
import base64
import json
import pathlib
import random
import sys
import time
from datetime import datetime, timedelta
import urllib.error
import urllib.request

REPO_ROOT = pathlib.Path(__file__).resolve().parents[1]
DEFAULT_PAYLOAD_FILE = REPO_ROOT / "scripts" / "sample_lpr_payload.json"

TIME_FORMAT = "%Y-%m-%d %H:%M:%S"
FAKE_SNAPSHOT = base64.b64encode(b"\xff\xd8\xff\xe0ias-counting-snapshot").decode("ascii")

VEHICLE_TYPES = (
    "car",
    "motorbike",
    "bus",
    "truck",
    "van",
    "suv",
    "fire_engine",
    "ambulance",
    "bicycle",
    "other",
)


def extract_payload(path):
    """Extract the JSON body from a raw capture (headers/log lines allowed)."""
    text = path.read_text(encoding="utf-8", errors="replace")

    body_marker = "Body:"
    marker_index = text.find(body_marker)
    if marker_index != -1:
        text = text[marker_index + len(body_marker):]

    start = text.find("{")
    end = text.rfind("}")
    if start == -1 or end == -1 or end <= start:
        raise ValueError(f"Could not locate a JSON object in {path}")

    return json.loads(text[start:end + 1])


def build_counting_payload(window_end, lane_counts):
    """Milesight vehicle-counting report for a one-hour window."""
    window_start = window_end - timedelta(hours=1)

    data_list = []
    for index, count in enumerate(lane_counts, start=1):
        entry = {
            f"lane_{index}": str(index),
            f"custom_lane_name_{index}": f"Lane {index}",
            f"total_vehicle_{index}": str(count),
            f"count_type_car_{index}": str(count),
            f"count_type_motorcycle_{index}": "0",
            f"count_type_non_motor_{index}": "0",
            f"count_type_small_vehicle_{index}": str(count),
            f"count_type_medium_vehicle_{index}": "0",
            f"count_type_large_vehicle_{index}": "0",
        }
        for vehicle_type in VEHICLE_TYPES:
            entry[f"{vehicle_type}_{index}"] = str(count) if vehicle_type == "car" else "0"
        data_list.append(entry)

    total = sum(lane_counts)
    data_list.append(
        {
            "lane_total": "",
            "total_vehicle_total": str(total),
            "count_type_car_total": str(total),
            "count_type_motorcycle_total": "0",
            "count_type_non_motor_total": "0",
            "count_type_small_vehicle_total": str(total),
            "count_type_medium_vehicle_total": "0",
            "count_type_large_vehicle_total": "0",
            **{
                f"{vehicle_type}_total": str(total) if vehicle_type == "car" else "0"
                for vehicle_type in VEHICLE_TYPES
            },
        }
    )

    return {
        "event_type": "vehicle_counting",
        "device_name": "Network Camera",
        "gps": "",
        "gps_latitude": "",
        "gps_longitude": "",
        "mac_address": "AA:BB:CC:DD:EE:FF",
        "sn": "SIMULATED",
        "time": window_end.strftime(TIME_FORMAT),
        "start_counting_time": window_start.strftime(TIME_FORMAT),
        "end_counting_time": window_end.strftime(TIME_FORMAT),
        "data_list": data_list,
        "full_snapshot": FAKE_SNAPSHOT,
    }


def parse_lane_counts(value):
    counts = []
    for part in str(value).split(","):
        part = part.strip()
        if not part:
            continue
        try:
            counts.append(max(0, int(part)))
        except ValueError:
            raise SystemExit(f"Invalid lane count '{part}'") from None
    if not counts:
        raise SystemExit("No lane counts provided")
    return counts


def post_json(url, payload, timeout):
    data = json.dumps(payload).encode("utf-8")
    request = urllib.request.Request(url, data=data, method="POST")
    request.add_header("Content-Type", "application/json")
    request.add_header("Accept", "*/*")

    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return response.status, response.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as error:
        return error.code, error.read().decode("utf-8", "replace")


def main():
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--url", required=True, help="Full ingest URL including camera key and secret")
    parser.add_argument("--mode", choices=("lpr", "counting"), default="lpr", help="Payload type to send")
    parser.add_argument("--file", default=str(DEFAULT_PAYLOAD_FILE), help="JSON payload file (lpr mode); defaults to the bundled synthetic sample")
    parser.add_argument("--repeat", type=int, default=1, help="Number of payloads to send")
    parser.add_argument("--interval", type=float, default=2.0, help="Seconds between payloads")
    parser.add_argument("--timeout", type=float, default=30.0, help="HTTP timeout in seconds")
    parser.add_argument("--vary-plate", action="store_true", help="Vary the plate per repetition (lpr mode)")
    parser.add_argument("--lane-counts", default="12,8,5", help="Comma-separated counts (counting mode)")
    parser.add_argument("--window-end", default="", help="Window end 'YYYY-MM-DD HH:MM:SS' (counting mode, default: current hour)")
    parser.add_argument("--no-jitter", action="store_true", help="Disable random variation across repeated counting windows")
    args = parser.parse_args()

    if args.repeat < 1:
        sys.exit("--repeat must be >= 1")

    if args.mode == "counting":
        base_counts = parse_lane_counts(args.lane_counts)

        if args.window_end:
            try:
                base_end = datetime.strptime(args.window_end, TIME_FORMAT)
            except ValueError:
                sys.exit("--window-end must be 'YYYY-MM-DD HH:MM:SS'")
        else:
            base_end = datetime.now().replace(minute=0, second=0, microsecond=0)

        print(f"Posting {args.repeat} counting report(s) to {args.url}")
        print(f"  lanes={base_counts} window ends {base_end.strftime(TIME_FORMAT)} (hourly steps)")

        for index in range(args.repeat):
            window_end = base_end - timedelta(hours=args.repeat - 1 - index)
            counts = list(base_counts)
            if args.repeat > 1 and not args.no_jitter:
                counts = [max(0, round(count * random.uniform(0.55, 1.45))) for count in counts]

            status, text = post_json(args.url, build_counting_payload(window_end, counts), args.timeout)
            print(f"[{index + 1}/{args.repeat}] {window_end.strftime(TIME_FORMAT)} -> HTTP {status} {text.strip()}")

            if status >= 400:
                sys.exit(1)
            if index < args.repeat - 1:
                time.sleep(max(args.interval, 0))
    else:
        payload_path = pathlib.Path(args.file).expanduser()
        if not payload_path.is_file():
            sys.exit(f"Payload file not found: {payload_path}")

        try:
            payload = extract_payload(payload_path)
        except (ValueError, json.JSONDecodeError) as error:
            sys.exit(f"Could not parse the payload: {error}")

        print(
            f"Loaded payload from {payload_path}\n"
            f"  plate={payload.get('plate')!r} type={payload.get('type')!r} "
            f"vehicle={payload.get('vehicle_type')!r} brand={payload.get('Vehicle Brand')!r}"
        )
        print(f"Posting {args.repeat} event(s) to {args.url}")

        for index in range(args.repeat):
            body = dict(payload)
            if args.vary_plate and index:
                body["plate"] = f"{payload.get('plate', 'NA')}-{index + 1}"

            status, text = post_json(args.url, body, args.timeout)
            print(f"[{index + 1}/{args.repeat}] HTTP {status} {text.strip()}")

            if status >= 400:
                sys.exit(1)
            if index < args.repeat - 1:
                time.sleep(max(args.interval, 0))

    print("Done.")


if __name__ == "__main__":
    main()
