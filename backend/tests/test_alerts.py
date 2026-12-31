"""Road violation alert endpoint tests."""

from datetime import datetime, timedelta, timezone

from models import RoadViolationAlert


def _auth(token):
    return {"Authorization": f"Bearer {token}"}


def _iso_utc(value):
    return value.astimezone(timezone.utc).replace(tzinfo=None).isoformat() + "Z"


def test_alerts_require_auth(client):
    assert client.get("/api/alerts").status_code == 401
    assert client.get("/api/alerts/summary").status_code == 401
    assert client.post("/api/alerts/test").status_code == 401
    assert client.post("/api/alerts/1/resolve").status_code == 401


def test_create_test_alert_and_summary(app, client, admin_token):
    response = client.post(
        "/api/alerts/test",
        json={"plate": "WXY 1234", "violation_type": "No seatbelt"},
        headers=_auth(admin_token),
    )
    assert response.status_code == 201
    alert = response.get_json()["alert"]
    assert alert["plate"] == "WXY 1234"
    assert alert["violation_type"] == "No seatbelt"
    assert alert["resolved"] is False
    assert alert["resolved_by"] is None
    assert alert["camera"] is not None  # attached to the first camera

    summary = client.get("/api/alerts/summary", headers=_auth(admin_token)).get_json()
    assert summary["unresolved_count"] == 1
    assert summary["latest"]["id"] == alert["id"]

    with app.app_context():
        stored = RoadViolationAlert.query.one()
        assert stored.camera.key == "camera-1"
        assert stored.raw_payload is not None


def test_test_alert_rejects_non_object(client, admin_token):
    response = client.post(
        "/api/alerts/test", json=[1, 2], headers=_auth(admin_token)
    )
    assert response.status_code == 400
    assert response.get_json()["code"] == "INVALID_PAYLOAD"


def test_resolve_records_username(app, client, admin_token, viewer_token):
    created = client.post(
        "/api/alerts/test", json={}, headers=_auth(admin_token)
    ).get_json()["alert"]

    response = client.post(
        f"/api/alerts/{created['id']}/resolve", headers=_auth(viewer_token)
    )
    assert response.status_code == 200
    body = response.get_json()
    assert body["changed"] is True
    assert body["alert"]["resolved"] is True
    assert body["alert"]["resolved_by"] == "viewer1"
    assert body["alert"]["resolved_at"] is not None

    summary = client.get("/api/alerts/summary", headers=_auth(admin_token)).get_json()
    assert summary["unresolved_count"] == 0
    assert summary["latest"] is None

    # Resolving again is an idempotent no-op and keeps the first resolver.
    again = client.post(
        f"/api/alerts/{created['id']}/resolve", headers=_auth(admin_token)
    )
    assert again.status_code == 200
    assert again.get_json()["changed"] is False
    assert again.get_json()["alert"]["resolved_by"] == "viewer1"


def test_list_filters_and_pagination(client, admin_token):
    for _ in range(4):
        client.post("/api/alerts/test", json={}, headers=_auth(admin_token))

    first = client.post("/api/alerts/test", json={}, headers=_auth(admin_token)).get_json()[
        "alert"
    ]
    client.post(f"/api/alerts/{first['id']}/resolve", headers=_auth(admin_token))

    all_alerts = client.get("/api/alerts", headers=_auth(admin_token)).get_json()
    assert all_alerts["total"] == 5
    assert all_alerts["unresolved_count"] == 4
    assert all_alerts["items"][0]["id"] == first["id"]  # newest first

    unresolved = client.get(
        "/api/alerts?status=unresolved", headers=_auth(admin_token)
    ).get_json()
    assert unresolved["total"] == 4

    resolved = client.get(
        "/api/alerts?status=resolved", headers=_auth(admin_token)
    ).get_json()
    assert resolved["total"] == 1
    assert resolved["items"][0]["id"] == first["id"]

    bad = client.get("/api/alerts?status=nonsense", headers=_auth(admin_token))
    assert bad.status_code == 400

    paged = client.get(
        "/api/alerts?per_page=2&page=2", headers=_auth(admin_token)
    ).get_json()
    assert paged["page"] == 2
    assert paged["pages"] == 3
    assert len(paged["items"]) == 2


def test_resolve_unknown_alert(client, admin_token):
    response = client.post("/api/alerts/9999/resolve", headers=_auth(admin_token))
    assert response.status_code == 404
    assert response.get_json()["code"] == "ALERT_NOT_FOUND"


def test_list_filters_plate_and_lane(client, admin_token):
    headers = _auth(admin_token)

    # Camera-1 maps its lanes to global lanes 1 and 2 (see conftest).
    client.post(
        "/api/alerts/test",
        json={"plate": "AAA 111", "lane_index": 1},
        headers=headers,
    )
    client.post(
        "/api/alerts/test",
        json={"plate": "BBB 222", "lane_index": 2},
        headers=headers,
    )

    search = client.get("/api/alerts?q=aaa", headers=headers).get_json()
    assert search["total"] == 1
    assert search["items"][0]["plate"] == "AAA 111"
    assert search["items"][0]["lane_label"] == "Lane 1"
    assert search["lanes"] == [
        {"lane": 1, "name": "Lane 1"},
        {"lane": 2, "name": "Lane 2"},
        {"lane": 3, "name": "Lane 3"},
        {"lane": 4, "name": "Lane 4"},
        {"lane": 5, "name": "Lane 5"},
    ]

    lane = client.get("/api/alerts?lane=2", headers=headers).get_json()
    assert lane["total"] == 1
    assert lane["items"][0]["plate"] == "BBB 222"
    assert lane["items"][0]["lane_label"] == "Lane 2"

    # Configured but unused lane (camera-2 range) matches nothing.
    assert client.get("/api/alerts?lane=5", headers=headers).get_json()["total"] == 0
    # Unconfigured lane numbers match nothing either.
    assert client.get("/api/alerts?lane=99", headers=headers).get_json()["total"] == 0

    bad = client.get("/api/alerts?lane=abc", headers=headers)
    assert bad.status_code == 400
    assert bad.get_json()["code"] == "INVALID_LANE"


def test_list_filters_time_range(client, admin_token):
    headers = _auth(admin_token)
    client.post("/api/alerts/test", json={}, headers=headers)

    now = datetime.now(timezone.utc)
    past = _iso_utc(now - timedelta(hours=1))
    future = _iso_utc(now + timedelta(hours=1))

    within = client.get(f"/api/alerts?from={past}", headers=headers).get_json()
    assert within["total"] == 1

    after = client.get(f"/api/alerts?from={future}", headers=headers).get_json()
    assert after["total"] == 0

    before = client.get(f"/api/alerts?to={past}", headers=headers).get_json()
    assert before["total"] == 0

    window = client.get(
        f"/api/alerts?from={past}&to={future}", headers=headers
    ).get_json()
    assert window["total"] == 1
