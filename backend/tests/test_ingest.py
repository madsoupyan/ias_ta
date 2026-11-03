"""Camera ingest endpoint tests."""

from models import VehicleEvent
from services.image_service import resolve_snapshot_path
from tests.helpers import CAMERA_1_INGEST_URL, sample_payload


def test_ingest_rejects_unknown_camera(client):
    response = client.post("/api/ingest/unknown-camera/some-secret", json=sample_payload())
    assert response.status_code == 404
    assert response.get_json()["code"] == "UNKNOWN_CAMERA"


def test_ingest_rejects_bad_secret(client):
    response = client.post("/api/ingest/camera-1/wrong-secret", json=sample_payload())
    assert response.status_code == 401
    assert response.get_json()["code"] == "INVALID_CAMERA_SECRET"


def test_ingest_requires_json_content_type(client):
    response = client.post(
        CAMERA_1_INGEST_URL, data="not-json", content_type="text/plain"
    )
    assert response.status_code == 415


def test_ingest_rejects_payload_without_required_fields(client):
    response = client.post(CAMERA_1_INGEST_URL, json={"device": "Network Camera"})
    assert response.status_code == 400
    assert response.get_json()["code"] == "MISSING_FIELDS"


def test_ingest_stores_event_and_snapshots(app, client):
    response = client.post(CAMERA_1_INGEST_URL, json=sample_payload())

    assert response.status_code == 200
    body = response.get_json()
    assert body["status"] == "ok"
    assert isinstance(body["event_id"], int)

    with app.app_context():
        event = VehicleEvent.query.filter_by(id=body["event_id"]).first()
        assert event is not None
        assert event.camera.key == "camera-1"
        assert event.plate == "S1994"
        assert event.plate_type == "Visitor"  # payload "type" -> plate_type
        assert event.vehicle_type == "SUV"
        assert event.vehicle_color == "Black"
        assert event.vehicle_brand == "Bugatti"  # payload "Vehicle Brand"
        assert event.plate_color == "Black"
        assert event.direction == "Away"
        assert event.event_time is not None
        assert (event.event_time.year, event.event_time.month) == (2026, 11)
        assert event.received_at is not None

        full_path = resolve_snapshot_path(event.full_image_path)
        plate_path = resolve_snapshot_path(event.plate_image_path)
        assert full_path is not None and plate_path is not None

        with open(full_path, "rb") as handle:
            assert handle.read().startswith(b"\xff\xd8\xff")


def test_ingest_tolerates_malformed_images(app, client):
    payload = sample_payload()
    payload["plate_image"] = "definitely-not-base64!!!"
    payload["full_image"] = ""

    response = client.post(CAMERA_1_INGEST_URL, json=payload)
    assert response.status_code == 200

    with app.app_context():
        event = VehicleEvent.query.filter_by(id=response.get_json()["event_id"]).first()
        assert event is not None
        assert event.plate == "S1994"
        assert event.plate_image_path is None
        assert event.full_image_path is None


def test_ingest_is_scoped_per_camera(app, client):
    from tests.helpers import CAMERA_2_INGEST_URL

    camera_1 = client.post(CAMERA_1_INGEST_URL, json=sample_payload(plate="AAA111"))
    camera_2 = client.post(CAMERA_2_INGEST_URL, json=sample_payload(plate="BBB222"))
    assert camera_1.status_code == 200
    assert camera_2.status_code == 200

    with app.app_context():
        event_1 = VehicleEvent.query.filter_by(id=camera_1.get_json()["event_id"]).first()
        event_2 = VehicleEvent.query.filter_by(id=camera_2.get_json()["event_id"]).first()
        assert event_1.camera.key == "camera-1"
        assert event_2.camera.key == "camera-2"
