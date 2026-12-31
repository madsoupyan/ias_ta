"""Vehicle counting: ingestion, lane mapping, aggregates and history."""

from tests.helpers import (
    CAMERA_1_COUNTING_URL,
    CAMERA_1_INGEST_URL,
    CAMERA_2_INGEST_URL,
    auth_headers,
    sample_counting_payload,
    sample_counting_sample_payload,
)


def ingest_counting(client, url=None, **kwargs):
    response = client.post(url or CAMERA_1_INGEST_URL, json=sample_counting_payload(**kwargs))
    assert response.status_code == 200, response.get_json()
    return response.get_json()


def test_counting_ingest_stores_report_and_lanes(app, client):
    # Counting snapshots are opt-in (off by default to save disk)
    app.config["COUNTING_STORE_SNAPSHOTS"] = True
    body = ingest_counting(client, lane_counts=(12, 8, 5))
    assert body["duplicate"] is False

    with app.app_context():
        from models import VehicleCountLaneCount, VehicleCountReport
        from services.image_service import resolve_snapshot_path

        report = VehicleCountReport.query.filter_by(id=body["report_id"]).first()
        assert report is not None
        assert report.camera.key == "camera-1"
        assert report.window_start is not None and report.window_end is not None
        assert report.window_end.strftime("%Y-%m-%d %H:%M:%S") == "2026-11-02 10:00:00"

        # lane_1..lane_3 entries stored; the lane_total row is ignored
        assert VehicleCountLaneCount.query.filter_by(report_id=report.id).count() == 3
        lane_1 = VehicleCountLaneCount.query.filter_by(
            report_id=report.id, lane_index=1
        ).first()
        assert lane_1.total_vehicle == 12
        assert lane_1.car == 12  # per-type counters stored as sent
        assert lane_1.lane_name == "L1"

        assert resolve_snapshot_path(report.snapshot_path) is not None


def test_counting_ingest_is_idempotent(app, client):
    first = ingest_counting(client)
    second = ingest_counting(client)  # same window re-posted

    assert second["report_id"] == first["report_id"]
    assert second["duplicate"] is True

    with app.app_context():
        from models import VehicleCountReport

        assert VehicleCountReport.query.count() == 1


def test_counting_alias_endpoint_stores_report(app, client):
    response = client.post(
        CAMERA_1_COUNTING_URL, json=sample_counting_payload(lane_counts=(1, 2, 3))
    )
    assert response.status_code == 200

    with app.app_context():
        from models import VehicleCountReport

        assert VehicleCountReport.query.count() == 1


def test_counting_ingest_rejects_empty_data_list(client):
    payload = sample_counting_payload()
    payload["data_list"] = []

    response = client.post(CAMERA_1_INGEST_URL, json=payload)
    assert response.status_code == 400
    assert response.get_json()["code"] == "INVALID_COUNTING_PAYLOAD"


def test_counting_ingest_requires_secret(client):
    response = client.post(
        "/api/ingest/camera-1/wrong-secret", json=sample_counting_payload()
    )
    assert response.status_code == 401


def test_current_counts_maps_lanes_and_today(app, client, admin_token):
    # cam1 (lanes 1-2) and cam2 (lanes 3-5), all today
    ingest_counting(client, lane_counts=(12, 8, 5))  # cam1: lane1=12, lane2=8
    ingest_counting(
        client,
        url=CAMERA_2_INGEST_URL,
        end_time="2026-11-02 11:00:00",
        lane_counts=(5, 7, 9),  # cam2: lane1=5, lane2=7, lane3=9
    )
    # yesterday: must be excluded from "today"
    ingest_counting(client, end_time="2026-11-01 10:00:00", lane_counts=(999, 999, 999))

    response = client.get("/api/counts/current", headers=auth_headers(admin_token))
    assert response.status_code == 200
    body = response.get_json()

    counts = {lane["lane"]: lane["count"] for lane in body["lanes"]}
    assert counts == {1: 12, 2: 8, 3: 5, 4: 7, 5: 9}
    assert body["total"] == 12 + 8 + 5 + 7 + 9
    assert body["period"]["label"] == "Today"
    assert body["period"]["from"] == "2026-11-02T00:00:00"


def test_current_counts_ignores_unmapped_lanes(app, client, admin_token):
    # camera-1 only maps lanes 1-2; lane_3 must not leak into any lane/total
    ingest_counting(client, lane_counts=(1, 1, 100))

    response = client.get("/api/counts/current", headers=auth_headers(admin_token))
    counts = {lane["lane"]: lane["count"] for lane in response.get_json()["lanes"]}

    assert counts == {1: 1, 2: 1, 3: 0, 4: 0, 5: 0}
    assert response.get_json()["total"] == 2


def test_current_counts_requires_auth(client):
    assert client.get("/api/counts/current").status_code == 401


def test_history_counts_series(app, client, admin_token):
    for hour, count in ((8, 5), (9, 7), (10, 9)):
        ingest_counting(
            client, end_time=f"2026-11-02 {hour:02d}:00:00", lane_counts=(count, 0, 0)
        )
    ingest_counting(
        client,
        url=CAMERA_2_INGEST_URL,
        end_time="2026-11-02 09:00:00",
        lane_counts=(3, 0, 0),  # cam2 lane_1 -> global Lane 3
    )

    response = client.get(
        "/api/counts/history",
        query_string={"from": "2026-11-02T00:00:00", "to": "2026-11-03T00:00:00"},
        headers=auth_headers(admin_token),
    )
    assert response.status_code == 200
    body = response.get_json()

    assert body["bucket"] == "1h"
    assert len(body["buckets"]) == 24

    by_lane = {lane["lane"]: lane for lane in body["lanes"]}
    assert by_lane[1]["data"][8] == 5
    assert by_lane[1]["data"][9] == 7
    assert by_lane[1]["data"][10] == 9
    assert by_lane[3]["data"][9] == 3

    assert body["total_data"][9] == 7 + 3
    lane_totals = {item["lane"]: item["count"] for item in body["lane_totals"]}
    assert lane_totals[1] == 21
    assert lane_totals[3] == 3
    assert body["grand_total"] == 24
    assert body["has_data"] is True


def test_history_counts_accepts_preset_ranges(app, client, admin_token):
    from datetime import datetime

    now = datetime.now().replace(microsecond=0)
    ingest_counting(
        client,
        end_time=now.strftime("%Y-%m-%d %H:%M:%S"),
        lane_counts=(4, 0, 0),
    )

    response = client.get(
        "/api/counts/history", query_string={"range": "1d"}, headers=auth_headers(admin_token)
    )
    assert response.status_code == 200
    body = response.get_json()
    assert body["bucket"] == "1h"
    assert body["grand_total"] == 4


def test_history_range_validation(app, client, admin_token):
    headers = auth_headers(admin_token)

    assert (
        client.get("/api/counts/history", query_string={"range": "nope"}, headers=headers).status_code
        == 400
    )
    assert (
        client.get("/api/counts/history", query_string={"from": "2026-11-02T00:00:00"}, headers=headers).status_code
        == 400
    )
    bad_order = client.get(
        "/api/counts/history",
        query_string={"from": "2026-11-03T00:00:00", "to": "2026-11-02T00:00:00"},
        headers=headers,
    )
    assert bad_order.status_code == 400
    assert bad_order.get_json()["code"] == "INVALID_RANGE"

    assert client.get("/api/counts/history", query_string={"range": "1d"}).status_code == 401


def test_prune_removes_old_counting_reports(app, client, admin_token):
    from datetime import timedelta

    ingest_counting(client)

    with app.app_context():
        from extensions import db as test_db
        from models import VehicleCountReport
        from utils import utcnow

        report = VehicleCountReport.query.first()
        report.received_at = utcnow() - timedelta(days=400)
        test_db.session.commit()

    runner = app.test_cli_runner()
    result = runner.invoke(args=["prune-events", "--days", "90"])
    assert result.exit_code == 0
    assert "1 counting report(s)" in result.output

    with app.app_context():
        from models import VehicleCountReport

        assert VehicleCountReport.query.count() == 0


def ingest_sample(client, total, event_time, lane_no="1", url=None):
    response = client.post(
        url or CAMERA_1_INGEST_URL,
        json=sample_counting_sample_payload(
            lane_no=lane_no, total=total, event_time=event_time
        ),
    )
    assert response.status_code == 200, response.get_json()
    return response.get_json()


def lane_rows(app, lane_index=1):
    """(sample time, delta, car delta, raw total) per stored lane row."""
    with app.app_context():
        from models import VehicleCountLaneCount, VehicleCountReport

        rows = (
            VehicleCountLaneCount.query.join(
                VehicleCountReport,
                VehicleCountLaneCount.report_id == VehicleCountReport.id,
            )
            .filter(VehicleCountLaneCount.lane_index == lane_index)
            .order_by(VehicleCountReport.window_end.asc())
            .all()
        )
        return [
            (
                row.report.window_end.strftime("%Y-%m-%d %H:%M:%S"),
                row.total_vehicle,
                row.car,
                row.raw_total,
            )
            for row in rows
        ]


def test_retransmitted_sample_resplits_the_following_bucket(app, client):
    """A backfilled cumulative sample heals the reconnect spike in the next one."""
    ingest_sample(client, total=100, event_time="2026-12-10 10:00:00.000")
    ingest_sample(client, total=300, event_time="2026-12-10 12:00:00.000")  # spike: 200
    ingest_sample(client, total=200, event_time="2026-12-10 11:00:00.000")  # backfill

    assert lane_rows(app) == [
        ("2026-12-10 10:00:00", 100, 100, 100),
        ("2026-12-10 11:00:00", 100, 100, 200),
        ("2026-12-10 12:00:00", 100, 100, 300),  # re-split: no double count
    ]


def test_retransmission_arrival_order_does_not_change_totals(app, client):
    """Out-of-order buffers converge to the same deltas regardless of arrival."""
    ingest_sample(client, total=100, event_time="2026-12-10 10:00:00.000", lane_no="2")
    ingest_sample(client, total=400, event_time="2026-12-10 12:00:00.000", lane_no="2")
    ingest_sample(client, total=250, event_time="2026-12-10 11:00:00.000", lane_no="2")
    ingest_sample(client, total=200, event_time="2026-12-10 10:30:00.000", lane_no="2")

    deltas = [row[1] for row in lane_rows(app, lane_index=2)]
    assert deltas == [100, 100, 50, 150]
    assert sum(deltas) == 400  # matches the last raw reading: nothing lost or doubled


def test_retransmitted_sample_across_camera_reset(app, client):
    """A backfilled sample after the camera's counter reset re-baselines the rest."""
    ingest_sample(client, total=900, event_time="2026-12-10 23:00:00.000")
    ingest_sample(client, total=300, event_time="2026-12-11 01:00:00.000")
    ingest_sample(client, total=100, event_time="2026-12-11 00:30:00.000")

    assert [row[1] for row in lane_rows(app)] == [900, 100, 200]
