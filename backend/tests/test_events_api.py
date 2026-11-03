"""Data API tests: cameras, event pagination, snapshot delivery, users."""

from tests.helpers import CAMERA_1_INGEST_URL, auth_headers, sample_payload


def ingest_event(client, plate="S1994", event_time="2026-11-01 18:14:16.590", url=None):
    response = client.post(
        url or CAMERA_1_INGEST_URL,
        json=sample_payload(plate=plate, event_time=event_time),
    )
    assert response.status_code == 200, response.get_json()
    return response.get_json()["event_id"]


def test_data_endpoints_require_authentication(client):
    assert client.get("/api/cameras").status_code == 401
    assert client.get("/api/cameras/camera-1/events").status_code == 401
    assert client.get("/api/events/1/image/full").status_code == 401


def test_list_cameras_with_latest_event(client, admin_token):
    ingest_event(client, plate="OLD111", event_time="2026-11-01 10:00:00.000")
    ingest_event(client, plate="NEW222", event_time="2026-11-01 11:30:00.000")

    response = client.get("/api/cameras", headers=auth_headers(admin_token))
    assert response.status_code == 200

    cameras = {camera["key"]: camera for camera in response.get_json()["cameras"]}
    assert set(cameras.keys()) == {"camera-1", "camera-2"}
    assert cameras["camera-1"]["latest_event"]["plate"] == "NEW222"
    assert cameras["camera-1"]["latest_event"]["full_image_url"].startswith("/api/events/")
    assert cameras["camera-2"]["latest_event"] is None


def test_event_pagination_newest_first(client, admin_token):
    for index in range(15):
        ingest_event(
            client,
            plate=f"CAR{index:04d}",
            event_time=f"2026-11-01 10:{index:02d}:00.000",
        )

    headers = auth_headers(admin_token)
    page_1 = client.get(
        "/api/cameras/camera-1/events?page=1&per_page=10", headers=headers
    ).get_json()

    assert page_1["total"] == 15
    assert page_1["pages"] == 2
    assert len(page_1["items"]) == 10
    assert page_1["has_next"] is True
    assert page_1["has_prev"] is False
    assert page_1["items"][0]["plate"] == "CAR0014"

    page_2 = client.get(
        "/api/cameras/camera-1/events?page=2&per_page=10", headers=headers
    ).get_json()

    assert len(page_2["items"]) == 5
    assert page_2["has_next"] is False
    assert page_2["has_prev"] is True


def test_camera_events_unknown_camera(client, admin_token):
    response = client.get("/api/cameras/nope/events", headers=auth_headers(admin_token))
    assert response.status_code == 404


def test_event_image_delivery(client, admin_token):
    event_id = ingest_event(client)
    headers = auth_headers(admin_token)

    response = client.get(f"/api/events/{event_id}/image/full", headers=headers)
    assert response.status_code == 200
    assert response.mimetype == "image/jpeg"
    assert response.data.startswith(b"\xff\xd8\xff")

    assert (
        client.get(f"/api/events/{event_id}/image/bogus", headers=headers).status_code
        == 404
    )
    assert client.get("/api/events/999999/image/full", headers=headers).status_code == 404


def test_users_api_requires_admin(client, admin_token, viewer_token):
    assert client.get("/api/users", headers=auth_headers(viewer_token)).status_code == 403
    assert (
        client.post(
            "/api/users",
            json={"username": "nope", "password": "nope-password", "role": "viewer"},
            headers=auth_headers(viewer_token),
        ).status_code
        == 403
    )

    response = client.get("/api/users", headers=auth_headers(admin_token))
    assert response.status_code == 200
    assert any(user["username"] == "admin" for user in response.get_json()["users"])


def test_user_management_guards(client, admin_token):
    headers = auth_headers(admin_token)

    created = client.post(
        "/api/users",
        json={
            "username": "ops1",
            "password": "ops-password-123",
            "role": "viewer",
            "display_name": "Operations",
        },
        headers=headers,
    )
    assert created.status_code == 201
    user_id = created.get_json()["user"]["id"]

    duplicate = client.post(
        "/api/users",
        json={"username": "ops1", "password": "ops-password-123", "role": "viewer"},
        headers=headers,
    )
    assert duplicate.status_code == 409

    short_password = client.post(
        "/api/users",
        json={"username": "ops2", "password": "short", "role": "viewer"},
        headers=headers,
    )
    assert short_password.status_code == 400
    assert short_password.get_json()["code"] == "INVALID_PASSWORD"

    # Admins cannot lock themselves out.
    me = client.get("/api/auth/me", headers=headers).get_json()["user"]
    self_deactivate = client.patch(
        f"/api/users/{me['id']}", json={"is_active": False}, headers=headers
    )
    assert self_deactivate.status_code == 400
    assert self_deactivate.get_json()["code"] == "CANNOT_DEACTIVATE_SELF"

    self_demote = client.patch(
        f"/api/users/{me['id']}", json={"role": "viewer"}, headers=headers
    )
    assert self_demote.status_code == 400

    promoted = client.patch(
        f"/api/users/{user_id}", json={"role": "admin"}, headers=headers
    )
    assert promoted.status_code == 200
    assert promoted.get_json()["user"]["role"] == "admin"

    deleted = client.delete(f"/api/users/{user_id}", headers=headers)
    assert deleted.status_code == 200

    assert client.delete(f"/api/users/{me['id']}", headers=headers).status_code == 400


def test_event_retention_prune_command(app, client, admin_token):
    """The retention CLI deletes aged events together with their snapshots."""
    event_id = ingest_event(client)

    with app.app_context():
        from datetime import timedelta

        from extensions import db as test_db
        from models import VehicleEvent
        from utils import utcnow

        event = test_db.session.get(VehicleEvent, event_id)
        event.received_at = utcnow() - timedelta(days=400)
        test_db.session.commit()

    runner = app.test_cli_runner()

    dry_run = runner.invoke(args=["prune-events", "--days", "90", "--dry-run"])
    assert dry_run.exit_code == 0
    assert "Would delete 1 event(s)" in dry_run.output

    result = runner.invoke(args=["prune-events", "--days", "90"])
    assert result.exit_code == 0
    assert "1 event(s)" in result.output

    with app.app_context():
        from models import VehicleEvent

        assert VehicleEvent.query.count() == 0
