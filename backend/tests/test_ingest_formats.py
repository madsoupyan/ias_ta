"""Ingest format tests: Regular (ANPR) events vs flat counting samples.

The camera sends several payload shapes; these tests pin down the routing so
counting samples can never be stored as events (and vice versa), which is
exactly what went wrong in the first cloud deployment.
"""

from models import VehicleCountLaneCount, VehicleCountReport, VehicleEvent
from services.image_service import resolve_snapshot_path
from tests.helpers import (
    CAMERA_1_INGEST_URL,
    sample_counting_sample_payload,
    sample_regular_payload,
)


def test_regular_payload_with_rule_metadata_is_stored_as_event(app, client):
    """Regular (ANPR) payloads carry a data_list of rule metadata, not counts."""
    response = client.post(CAMERA_1_INGEST_URL, json=sample_regular_payload())

    assert response.status_code == 200, response.get_json()
    assert "event_id" in response.get_json()

    with app.app_context():
        event = VehicleEvent.query.filter_by(id=response.get_json()["event_id"]).first()
        assert event is not None
        # New field names are mapped
        assert event.plate == "BPK1131B"  # payload "license_plate"
        assert event.vehicle_type == "Car"
        assert event.vehicle_brand == "Chevrolet"
        assert event.direction == "Approach"
        assert event.confidence == "0.28"  # payload "plate_confidence"
        assert event.device == "Traffic Sensing Camera"  # payload "device_name"
        # Lane data from "lane_no." / "custom_lane_name"
        assert event.lane_index == 1
        assert event.lane_name == "Lane1"

        # Snapshots mapped from the Regular field names
        plate_path = resolve_snapshot_path(event.plate_image_path)
        full_path = resolve_snapshot_path(event.full_image_path)
        assert plate_path is not None  # license_plate_snapshot
        assert full_path is not None  # full_snapshot

        # ...and it was NOT treated as a counting payload
        assert VehicleCountReport.query.count() == 0
        assert VehicleCountLaneCount.query.count() == 0


def test_regular_payload_placeholders_are_normalized(app, client):
    """'-' image/field placeholders become None instead of junk values."""
    payload = sample_regular_payload(plate="No Plates")
    payload["license_plate_snapshot"] = "-"
    payload["full_snapshot"] = "-"
    payload["vehicle_brand"] = "-"
    payload["plate_type"] = "-"

    response = client.post(CAMERA_1_INGEST_URL, json=payload)
    assert response.status_code == 200

    with app.app_context():
        event = VehicleEvent.query.filter_by(id=response.get_json()["event_id"]).first()
        assert event.plate == "No Plates"
        assert event.vehicle_brand is None
        assert event.plate_type is None
        assert event.plate_image_path is None
        assert event.full_image_path is None


def test_flat_counting_sample_is_stored_as_counting(app, client):
    """Flat counting samples must never pollute the detection history."""
    response = client.post(
        CAMERA_1_INGEST_URL, json=sample_counting_sample_payload(lane_no=1, total=100)
    )

    assert response.status_code == 200, response.get_json()
    body = response.get_json()
    assert body["report_id"] is not None
    assert body["duplicate"] is False

    with app.app_context():
        assert VehicleEvent.query.count() == 0

        report = VehicleCountReport.query.filter_by(id=body["report_id"]).first()
        assert report is not None
        assert report.count_mode == "cumulative"
        assert report.event_type == "Vehicle Counting"
        assert report.window_end.strftime("%Y-%m-%d %H:%M:%S") == "2026-11-03 11:36:38"

        lane = VehicleCountLaneCount.query.filter_by(report_id=report.id).first()
        assert lane.lane_index == 1  # from the "lane_no." key
        assert lane.lane_name == "Lane1"
        # First sample: the camera's value is today's count (reset at midnight)
        assert lane.total_vehicle == 100
        assert lane.raw_total == 100
        assert lane.car == 100
        assert lane.raw_counts is not None


def test_flat_counting_samples_are_delta_normalized(app, client):
    """Cumulative samples become per-interval deltas; resets contribute fully."""
    times_and_totals = [
        ("2026-11-03 10:00:00", 100),  # first sample of the (test) day
        ("2026-11-03 10:05:00", 140),  # +40
        ("2026-11-03 10:10:00", 140),  # unchanged -> skipped entirely
        ("2026-11-03 10:15:00", 175),  # +35
        ("2026-11-03 10:20:00", 7),    # counter reset (-> 7)
    ]

    for event_time, total in times_and_totals:
        response = client.post(
            CAMERA_1_INGEST_URL,
            json=sample_counting_sample_payload(
                lane_no=1, total=total, event_time=event_time
            ),
        )
        assert response.status_code == 200, response.get_json()

    with app.app_context():
        reports = VehicleCountReport.query.order_by(VehicleCountReport.window_end).all()
        assert len(reports) == 4  # unchanged sample produced no new report

        deltas = [
            report.lanes[0].total_vehicle for report in reports
        ]
        assert deltas == [100, 40, 35, 7]

        raw_totals = [report.lanes[0].raw_total for report in reports]
        assert raw_totals == [100, 140, 175, 7]


def test_flat_counting_totals_reach_the_dashboard_endpoints(app, client, admin_token):
    """Deltas aggregate into the current card and the history series."""
    from tests.helpers import CAMERA_2_INGEST_URL, auth_headers

    # camera-1 lane_no 1 -> global Lane 1; camera-2 lane_no 1 -> global Lane 3
    client.post(
        CAMERA_1_INGEST_URL,
        json=sample_counting_sample_payload(
            lane_no=1, total=100, event_time="2026-11-03 08:00:00"
        ),
    )
    client.post(
        CAMERA_1_INGEST_URL,
        json=sample_counting_sample_payload(
            lane_no=1, total=260, event_time="2026-11-03 09:00:00"
        ),
    )
    client.post(
        CAMERA_2_INGEST_URL,
        json=sample_counting_sample_payload(
            lane_no=1, total=50, event_time="2026-11-03 09:00:00"
        ),
    )

    headers = auth_headers(admin_token)

    current = client.get("/api/counts/current", headers=headers).get_json()
    counts = {lane["lane"]: lane["count"] for lane in current["lanes"]}
    assert counts[1] == 260  # 100 + 160
    assert counts[3] == 50
    assert current["total"] == 310

    history = client.get(
        "/api/counts/history",
        query_string={"from": "2026-11-03T00:00:00", "to": "2026-11-04T00:00:00"},
        headers=headers,
    ).get_json()
    assert history["bucket"] == "1h"
    lane_1 = next(lane for lane in history["lanes"] if lane["lane"] == 1)
    assert lane_1["data"][8] == 100  # 08:00 bucket
    assert lane_1["data"][9] == 160  # 09:00 bucket
    assert history["grand_total"] == 310


def test_counting_snapshot_not_stored_by_default(app, client):
    """The counting upload's full_snapshot is skipped unless opted in."""
    payload = sample_counting_sample_payload(lane_no=1, total=42)
    payload["full_snapshot"] = "not-used"

    response = client.post(CAMERA_1_INGEST_URL, json=payload)
    assert response.status_code == 200

    with app.app_context():
        report = VehicleCountReport.query.filter_by(
            id=response.get_json()["report_id"]
        ).first()
        assert report.snapshot_path is None


def test_prune_junk_events_removes_miscounted_rows(app, client):
    """Rows miscounted from counting payloads (no plate/type/image) are purged."""
    junk = client.post(CAMERA_1_INGEST_URL, json={"time": "2026-11-03 10:00:00"})
    assert junk.status_code == 200
    keeper = client.post(CAMERA_1_INGEST_URL, json=sample_regular_payload())
    assert keeper.status_code == 200

    runner = app.test_cli_runner()
    dry_run = runner.invoke(args=["prune-junk-events", "--dry-run"])
    assert "Would delete 1 junk event(s)." in dry_run.output

    result = runner.invoke(args=["prune-junk-events"])
    assert result.exit_code == 0
    assert "Deleted 1 junk event(s)." in result.output

    with app.app_context():
        remaining = VehicleEvent.query.all()
        assert len(remaining) == 1
        assert remaining[0].id == keeper.get_json()["event_id"]


def test_event_lane_labels_in_api(app, client, admin_token):
    """Lane labels map through CAMERA_x_LANES; legacy events show none."""
    from tests.helpers import CAMERA_2_INGEST_URL, auth_headers, sample_payload

    # camera-1 lane 1 -> global Lane 1
    client.post(CAMERA_1_INGEST_URL, json=sample_regular_payload(lane_no="1"))
    # camera-2 lane 1 -> global Lane 3 (CAMERA_2_LANES=3,4,5)
    client.post(
        CAMERA_2_INGEST_URL,
        json=sample_regular_payload(plate="LANE002", lane_no="1"),
    )
    # legacy LPR payloads carry no lane data
    client.post(CAMERA_1_INGEST_URL, json=sample_payload(plate="LEGACY1"))

    headers = auth_headers(admin_token)

    camera_1 = client.get("/api/cameras/camera-1/events", headers=headers).get_json()
    by_plate = {item["plate"]: item for item in camera_1["items"]}
    assert by_plate["BPK1131B"]["lane_label"] == "Lane 1"
    assert by_plate["BPK1131B"]["lane_index"] == 1
    assert by_plate["BPK1131B"]["lane_name"] == "Lane1"
    assert by_plate["LEGACY1"]["lane_label"] is None
    assert by_plate["LEGACY1"]["lane_index"] is None

    camera_2 = client.get("/api/cameras/camera-2/events", headers=headers).get_json()
    assert camera_2["items"][0]["lane_label"] == "Lane 3"
    assert camera_2["items"][0]["lane_index"] == 1
