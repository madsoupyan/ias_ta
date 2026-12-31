# iAS Traffic Analysis

Traffic analysis dashboard for **Milesight TrafficX** series cameras, styled to
match the iAS (Integrated Automation System) product family.

Each camera posts its license-plate recognition payload over HTTP; this stack
stores the events and snapshots, then serves a live dashboard with:

- **Two cameras side by side** — detection history per camera, auto-sized to
  fill the card. (The latest-snapshot panel is intentionally hidden for now;
  flip `SHOW_LATEST_SNAPSHOT` in `CameraTrafficPanel.vue` to bring it back —
  its component and the image pipeline remain in place.)
- **Vehicle counting card** — per-lane counts and the day's total, from the
  camera's dedicated vehicle-counting HTTP POST.
- **Counting history chart** — stacked hourly (adaptive) bars per lane plus a
  total trend line, with 5m…1y presets and a custom range.
- Live auto-refresh every 5 seconds (pauses while the tab is hidden).
- Snapshot lightbox — click any history thumbnail to view the full frame.
- Paginated history (as many rows as the card fits, newest first): license
  plate, snapshot, vehicle type, lane, date & time.
- Username/password authentication with **Administrator** and **Viewer** roles
  and a user management page.
- Dark / light theme. The dashboard fits a single screen on 1200px+ viewports.

---

## Architecture

```
 Milesight camera 1 ─┐  POST /api/ingest/camera-1/<secret>        (LPR events)
 Milesight camera 2 ─┤  POST /api/ingest/camera-2/<secret>        (LPR events)
                     │  POST /api/ingest/counting/<key>/<secret>  (counting reports)
                     ▼
              ┌─────────────┐      ┌────────────────┐      ┌──────────────┐
  Browser ──▶ │  frontend   │─────▶│    backend     │─────▶│  PostgreSQL  │
 (HTTPS via   │ nginx :80   │ /api │ Flask+gunicorn │      │ events +     │
  your LB)    │ SPA + proxy │      │    :8000       │      │ counts       │
              └─────────────┘      │                │─────▶ snapshot volume
                                   └────────────────┘       (JPEG files)
```

- **backend/** — Flask application following a scalable layout
  (`routes/`, `services/`, `models/`, `middleware/`), SQLAlchemy + Alembic
  migrations, JWT auth, ingest endpoint.
- **frontend/** — Vue 3 + Vite SPA in the iAS visual language, built into an
  nginx image that also reverse-proxies `/api/*` to the backend.
- **scripts/** — camera simulator for testing without hardware.

Only the frontend port is published. Put your TLS-terminating reverse proxy or
load balancer in front of it (see [Cloud deployment](#cloud-deployment)); the
backend container is reachable only inside the compose network.

[![Architecture diagram of madsoupyan/ias_ta](https://gitdiagram.com/madsoupyan/ias_ta/diagram.png)](https://gitdiagram.com/madsoupyan/ias_ta?utm_source=readme&utm_medium=picture)

---

## Quick start

```bash
# 1. Configure the stack
cp .env.example .env
#    Set JWT_SECRET and ADMIN_PASSWORD (generate secrets with):
#    python3 -c "import secrets; print(secrets.token_urlsafe(48))"
#    Set the camera secrets/names you want.

# 2. Build and start
docker compose up -d --build

# 3. Open the dashboard
#    http://localhost:8080        (sign in with ADMIN_USERNAME / ADMIN_PASSWORD)
```

The backend automatically applies database migrations, seeds the first
administrator and syncs the camera registry on startup — all idempotent.

### Registering the cameras

Each camera posts to an ingest URL that embeds its key and secret:

```
https://<your-domain>/api/ingest/<CAMERA_x_KEY>/<CAMERA_x_SECRET>
```

In the Milesight web UI, configure the HTTP POST / alarm-upload target to that
URL (a synthetic sample lives at `scripts/sample_lpr_payload.json`, and you can
keep a real capture locally as `LPR payload.txt`, which is git-ignored). The
same URL accepts both the camera's detection events and its **vehicle
counting** reports; the payload shape is auto-detected:

| Payload | Identifying fields | Stored as |
|---|---|---|
| Legacy LPR | `plate`, `plate_image`, `full_image` | detection event |
| Regular (ANPR) | `license_plate`, `license_plate_snapshot` / `vehicle_snapshot` / `full_snapshot`, plus a `data_list` of rule metadata | detection event |
| Vehicle counting | `total_vehicle` / `count_type_*` counters (flat real-time sample or windowed `data_list` report) | counting report |

If your firmware exposes a separate "vehicle counting" HTTP POST setting, you
can also use the explicit alias:

```
https://<your-domain>/api/ingest/counting/<CAMERA_x_KEY>/<CAMERA_x_SECRET>
```

`CAMERA_x_LANES` maps the camera's counting regions to the dashboard lanes, in
order: `CAMERA_1_LANES=1,2` means the camera's `lane_1`/`lane_2` regions are
shown as global **Lane 1** and **Lane 2**; `CAMERA_2_LANES=3,4,5` continues
with **Lane 3–5**. A lane number may belong to one camera only; counting
entries for unmapped regions are ignored (and logged) rather than guessed.

Test without hardware:

```bash
# one LPR event (reads the bundled synthetic sample)
python3 scripts/simulate_camera.py \
    --url http://localhost:8080/api/ingest/camera-1/<CAMERA_1_SECRET>

# simulate a burst with unique plates
python3 scripts/simulate_camera.py --url <ingest-url> --repeat 5 --interval 2 --vary-plate

# one vehicle counting report for the current hour
python3 scripts/simulate_camera.py --mode counting \
    --url http://localhost:8080/api/ingest/camera-1/<CAMERA_1_SECRET>

# 24 hourly counting reports ending now (populates the history chart)
python3 scripts/simulate_camera.py --mode counting --repeat 24 --interval 0.1 \
    --url http://localhost:8080/api/ingest/camera-2/<CAMERA_2_SECRET>
```

Notes:

- Keep `--interval` at `0.1` or higher — nginx ingests at most 30 requests per
  second per client and answers `429` beyond that.
- Counting reports are idempotent per camera and sample time: a re-posted
  sample (camera retry, repeated simulation) is ignored, so counts cannot be
  double-added.
- The camera's real-time counting counters are **cumulative** and reset at
  midnight on the camera. The backend normalizes them into per-interval deltas
  at ingest, so the card and chart always show counts per period (a counter
  drop counts as a reset and contributes its full new value; unchanged counter
  sets are skipped).
- With Milesight's **HTTP retransmission** enabled (requires an SD card), data
  recorded during a network outage is replayed once the camera reconnects. The
  backend ingests replays idempotently: duplicate LPR events (same camera +
  payload timestamp) are ignored, and backfilled cumulative counting samples
  are re-split into per-interval deltas so the history buckets are rebuilt in
  place and the reconnect spike disappears as the buffer drains.
- Counting uploads can carry a ~0.5 MB snapshot every few seconds. Those
  frames are not shown in the dashboard and are **not stored** unless
  `COUNTING_STORE_SNAPSHOTS=true` is set.

Cameras are declared purely through environment variables — add `CAMERA_3_*`
(with its own `CAMERA_3_LANES`); the dashboard grows automatically and extra
cameras wrap onto additional rows.

---

## API reference

| Method | Endpoint | Auth | Description |
|---|---|---|---|
| `POST` | `/api/ingest/<camera-key>/<secret>` | URL secret | Camera ingest (LPR events and counting reports, auto-detected) |
| `POST` | `/api/ingest/counting/<camera-key>/<secret>` | URL secret | Explicit vehicle-counting ingest alias (same payload) |
| `POST` | `/api/auth/login` | — | Sign in; returns access JWT, sets refresh cookie |
| `POST` | `/api/auth/refresh` | Refresh cookie | Rotates the refresh token, returns a new access JWT |
| `POST` | `/api/auth/logout` | Cookie | Revokes the refresh token, clears the cookie |
| `GET` | `/api/auth/me` | Bearer | Current user (role + permissions) |
| `GET` | `/api/cameras` | Bearer | Cameras with their latest event |
| `GET` | `/api/cameras/<key>/events?page=&per_page=` | Bearer | Paginated detection history (newest first) |
| `GET` | `/api/counts/current` | Bearer | Per-lane counts for "today" (anchored to the latest camera data) |
| `GET` | `/api/counts/history?range=1d` | Bearer | Counting series for a preset range (`5m,1h,6h,12h,1d,3d,1w,1mon,6mon,1y`) |
| `GET` | `/api/counts/history?from=&to=` | Bearer | Counting series for a custom range (≤ 5 years; ISO timestamps) |
| `GET` | `/api/events/<id>/image/plate` | Bearer | Stored plate crop (JPEG) |
| `GET` | `/api/events/<id>/image/full` | Bearer | Stored full frame (JPEG, conditional caching) |
| `GET` | `/api/users` | Admin | List accounts |
| `POST` | `/api/users` | Admin | Create account |
| `PATCH` | `/api/users/<id>` | Admin | Update role / name / password / active state |
| `DELETE` | `/api/users/<id>` | Admin | Delete account |
| `GET` | `/api/alerts?status=&q=&lane=&from=&to=&page=&per_page=` | Bearer | Road violation alerts (status / plate search / global lane / `received_at` range) |
| `GET` | `/api/alerts/summary` | Bearer | Unresolved alert count + newest open alert (dashboard card) |
| `POST` | `/api/alerts/<id>/resolve` | Bearer | Mark alert resolved; records the resolver's username |
| `POST` | `/api/alerts/test` | Bearer | **Temporary** — fabricate an alert for UI testing |
| `GET` | `/api/health` | — | Liveness/readiness probe |

Error responses are JSON: `{ "code": "INVALID_CAMERA_SECRET", "message": "..." }`.

### Road violation alerts

Road violation alerts appear on the dashboard's **Road Violation Alert** card,
which blinks and beeps until every alert is resolved. The **Alert History**
page (`/alerts`) lists all ingested alerts and lets any signed-in user resolve
them; the resolver's username and resolution time are recorded.

The Milesight violation payload schema is not confirmed yet, so the temporary
`POST /api/alerts/test` endpoint (authenticated) fabricates an alert for
testing. The production camera ingest path will be wired in once a real
violation capture is available.

### Counting history buckets

The history endpoint picks a bar size per range so the chart stays readable:

| Range | Bar | Range | Bar |
|---|---|---|---|
| `5m` | 1 min | `3d` | 3 h |
| `1h` | 5 min | `1w` | 6 h |
| `6h` | 15 min | `1mon` | 1 day |
| `12h` | 30 min | `6mon` / `1y` | 1 day |
| `1d` | 1 h | custom | closest of the above |

Ranges are anchored to the newest counting sample (falling back to the newest
detection event, then the server clock), so camera/server clock drift never
shows an empty "today". Per-lane series are stacked; the total is drawn as a
line and recomputed from the mapped lanes (the camera's own `lane_total` row is
ignored for aggregates).

Cumulative counting samples (see "Registering the cameras") are normalized to
per-interval deltas at ingest, so both "today" and the history bars show counts
for the period — not the camera's running total. A counter drop means the
camera reset its counters (midnight) and contributes its full new value.

## Data model

- `users` — credentials, role (`admin`/`viewer`), lockout counters.
- `refresh_tokens` — SHA-256 hashes of active refresh tokens (rotating, revocable).
- `cameras` — registry synced from environment variables.
- `vehicle_events` — one row per detection: all camera payload fields
  (plate, type, vehicle type/brand/colour, speed, direction, coordinates,
  confidence, lane, timestamps) plus paths to the stored plate crop / full
  frame JPEGs under `/data/snapshots/<camera>/<yyyy>/<mm>/<dd>/`. Both the
  legacy LPR and the Regular (ANPR) field names are mapped; the lane column
  shows the dashboard lane (mapped via `CAMERA_x_LANES`, falling back to the
  camera's own `custom_lane_name`, then `--` for legacy payloads).
- `vehicle_count_reports` — one row per counting sample or window, unique per
  camera/sample time (idempotent retries); `count_mode` records whether the
  payload was a windowed report or a cumulative real-time sample.
- `vehicle_count_lane_counts` — per-lane counters per report (`lane_index` as
  sent, `custom_lane_name`, total plus the 10 vehicle-type counters).
  Cumulative samples store **per-interval deltas**; the camera's raw reading is
  kept in `raw_total`/`raw_counts`. The global lane number is applied at query
  time from `CAMERA_x_LANES`.

Camera timestamps are stored and displayed exactly as sent by the camera (no
timezone conversion); `received_at` records the server-side receive time.
Counting windows use the same convention, which keeps hourly bars aligned with
the camera's own clock.

---

## Security notes

- **Access tokens** are short-lived JWTs (default 15 min) kept in JS memory only.
- **Refresh tokens** live in an `HttpOnly; Secure; SameSite=Strict` cookie
  scoped to `/api/auth`, are stored hashed server-side, rotate on every refresh,
  and are revoked on logout. Replaying a rotated token revokes the whole session
  (theft detection).
- **CSRF**: cookie-bearing endpoints additionally require an
  `X-Requested-With: XMLHttpRequest` header, which cross-site callers cannot set.
- **Brute-force lockout**: 5 failed sign-ins lock the account for 15 minutes
  (configurable via `LOGIN_MAX_ATTEMPTS` / `LOGIN_LOCKOUT_MINUTES`).
- **Ingest**: per-camera secrets are compared in constant time; malformed
  payloads and oversized bodies are rejected; images are size/format checked
  and stored outside the web root with traversal protection.
- **Deployment**: nginx sets a strict CSP and security headers; the backend
  trusts `X-Forwarded-*` from your terminating proxy and marks snapshot
  responses `Cache-Control: private`.
- Set `COOKIE_SECURE=true` (the default) whenever serving over HTTPS. Use
  `false` only for local HTTP testing.

### Cloud deployment

1. Point your existing reverse proxy / load balancer (with the TLS certificate)
   at this compose stack's frontend port (`FRONTEND_PORT`, default 8080).
2. Keep `COOKIE_SECURE=true`; traffic between your proxy and nginx can stay HTTP
   on the private network.
3. Cameras post to `https://<your-domain>/api/ingest/<key>/<secret>` — the same
   public origin as the dashboard, so no extra ports need to be exposed.

The full go-live checklist (secret rotation, TLS verification, camera
connectivity options, backups, monitoring) is in
[`docs/DEPLOYMENT.md`](docs/DEPLOYMENT.md).

## Operations

```bash
docker compose logs -f backend          # application logs (ingest, security, audit)
docker compose restart backend          # re-sync cameras after changing .env

# Reset a password (also clears the lockout and revokes active sessions):
docker compose exec backend flask --app wsgi set-user-password <username>

# Data retention (deletes old events, counting reports and their snapshots; cron-friendly):
docker compose exec -T backend flask --app wsgi prune-events --days 90 --dry-run
docker compose exec -T backend flask --app wsgi prune-events --days 90

# One-off cleanup: remove detection rows that older builds created from
# counting payloads (no plate/type/snapshot). Run --dry-run first:
docker compose exec -T backend flask --app wsgi prune-junk-events --dry-run
docker compose exec -T backend flask --app wsgi prune-junk-events

# Backups:
docker compose exec db pg_dump -U $POSTGRES_USER $POSTGRES_DB > backup.sql
docker run --rm -v ias-traffic_snapshots:/data -v "$PWD":/backup alpine \
    tar czf /backup/snapshots.tar.gz -C /data .

# Full reset (deletes database + snapshots):
docker compose down -v
```

## Security

A full audit (findings, fixes, residual risk and a go-live checklist) is kept
in [`docs/SECURITY.md`](docs/SECURITY.md). Key controls built into the stack:

- Short-lived access JWTs (in-memory) + rotating httpOnly refresh cookies with
  theft detection; uniform login errors (no account enumeration); per-account
  lockout and nginx rate limiting on login/ingest.
- Per-camera ingest secrets (constant-time compare), strict payload/size
  validation, and private, revalidatable snapshot delivery.
- Security audit logging (`security:` / `audit:` lines in `docker compose logs`).
- Hardened containers: unprivileged backend, no capabilities, read-only root
  filesystems, `no-new-privileges`.
- `Cache-Control: no-store` on API responses; strict CSP and security headers.

Re-run the vulnerability scans (commands in `docs/SECURITY.md`) and rebuild
images (`docker compose build --pull`) monthly.

## Local development

```bash
# Backend tests (in-memory SQLite, no server needed).
# Note: `--target base` keeps pip in the image so pytest can be installed.
cd backend
docker build --target base -t ias-traffic-backend:dev .
docker run --rm --user "$(id -u):$(id -g)" --entrypoint sh -v "$PWD:/app" -w /app \
    ias-traffic-backend:dev \
    -c "pip install --root-user-action=ignore -r requirements-dev.txt && python -m pytest -q"

# Frontend dev server (proxies /api to the running stack on :8080 by default)
cd frontend
npm install
VITE_DEV_API_TARGET=http://localhost:8080 npm run dev
```

## Repository layout

```
├── backend/
│   ├── routes/          # auth, ingest, cameras, counts, events, users, health
│   ├── services/        # business logic (auth, users, cameras, counting, events, images)
│   ├── models/          # SQLAlchemy models
│   ├── middleware/      # JWT auth decorators
│   ├── migrations/      # Alembic revisions
│   └── tests/           # pytest suite (42 tests)
├── frontend/
│   └── src/
│       ├── pages/       # Login, TrafficDashboard, Users
│       ├── components/  # iAS shell + dashboard components
│       └── utils/       # apiClient, authStore, image cache, theme, formatting
├── docs/
│   ├── DEPLOYMENT.md    # production / cloud go-live checklist
│   └── SECURITY.md      # security audit, remediation and residual risk
├── scripts/
│   ├── simulate_camera.py       # camera simulator (LPR + counting modes)
│   ├── sample_lpr_payload.json  # synthetic LPR payload for the simulator
│   └── test_endpoint.py         # local debug receiver for camera payloads
└── docker-compose.yml
```

## Troubleshooting

| Symptom | Check |
|---|---|
| `JWT_SECRET / ADMIN_PASSWORD is required` on startup | Fill both in `.env`. |
| Cameras return `401 INVALID_CAMERA_SECRET` | The secret in the URL must equal `CAMERA_x_SECRET`; restart the backend after editing `.env`. |
| `404 UNKNOWN_CAMERA` | The `CAMERA_x_KEY` in the URL does not exist or the camera was removed from `.env` (then it is deactivated). |
| Dashboard shows "No cameras configured" | Check `docker compose logs backend` for camera-sync errors. |
| Counting card stays at zero / "Waiting for the first counting report" | Enable the camera's vehicle-counting HTTP POST (same ingest URL, or the `/api/ingest/counting/...` alias) and make sure `CAMERA_x_LANES` maps its regions. `docker compose logs backend` warns about unmapped lanes. |
| Login fails after several attempts | Account lockout — wait 15 minutes or run `set-user-password`. |
