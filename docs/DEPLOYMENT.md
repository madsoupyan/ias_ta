# Deployment & go-live checklist

Production checklist for the iAS Traffic Analysis stack: publishing the
repository and running it on a cloud (or on-premise) server. Security context
lives in [`SECURITY.md`](SECURITY.md); this document is the practical
step-by-step.

---

## 1. Publishing the repository

The working tree is already prepared so that only publishable files are
tracked. Verify before the first commit:

```bash
git status --porcelain -uall | grep -v '^!!'     # files that would be committed
git check-ignore -v "LPR payload.txt" prompt1.txt "iAS_STT_UI_Example"
```

Expected: `LPR payload.txt`, `prompt*.txt` and `iAS_STT_UI_Example/` are
ignored; `.env` is ignored; no secrets appear in `git status`.

- [ ] Keep the repository **private** unless you are comfortable publishing the
      dashboard screenshots, sample payloads and the security audit. The
      bundled synthetic payload is fake, but decide consciously.
- [ ] Enable GitHub **secret scanning + push protection** (Settings → Code
      security) so a future `.env`-style slip is blocked at push time.
- [ ] Never commit `.env`; share configuration through `.env.example` only.
- [ ] Add a `LICENSE` if the repo is public.
- [ ] Run `gitleaks detect --no-git` (or GitHub's scan) once before making the
      remote public.

## 2. Server preparation

- [ ] Any Linux host with Docker Engine + Compose v2 and ~2 GB RAM.
- [ ] Firewall: expose only **80/443** (your TLS proxy). The compose stack
      publishes just the frontend port (`FRONTEND_PORT`, default 8080); the
      database and backend stay on the internal network.
- [ ] Create the deploy directory, clone/copy the project, then:

```bash
cp .env.example .env
chmod 600 .env
```

## 3. Secrets (rotate everything at go-live)

Never reuse the development values from any other machine.

- [ ] `JWT_SECRET` — `python3 -c "import secrets; print(secrets.token_urlsafe(48))"`
      (startup enforces ≥ 32 bytes; must differ from every camera secret).
- [ ] `ADMIN_PASSWORD` — a fresh 20+ character random value.
- [ ] `POSTGRES_PASSWORD` — a fresh random value.
- [ ] `CAMERA_x_SECRET` — fresh per camera; the secret appears in the ingest
      URL, so treat it as a bearer credential and rotate it if a log leaks.
- [ ] Store production secrets in a secrets manager (Vault, AWS/GCP Secrets
      Manager, etc.) and inject them at deploy time, not on disk, where
      feasible.

## 4. TLS and cookie settings

- [ ] Terminate TLS at your reverse proxy / load balancer and forward to the
      frontend container port.
- [ ] Keep `COOKIE_SECURE=true` (default; required for HTTPS).
- [ ] Set `COOKIE_DOMAIN` only if serving the dashboard from a parent domain.
- [ ] Verify after deploy: `curl -sI https://<domain>/ | grep -i strict-transport`
      and ensure login works (the refresh cookie must be `Secure`, `HttpOnly`,
      `SameSite=Strict`).

## 5. Camera connectivity (decide this first)

The dashboard is only as live as the ingest traffic reaching it. Cameras on a
private network (e.g. `10.10.10.x`) cannot POST to a cloud URL unless a path
exists. Pick one:

- [ ] **On-premise deployment** — run the stack on the camera site; remote in
      for the dashboard. Simplest and lowest-latency.
- [ ] **Site-to-site VPN / relay** — route the camera network to the cloud host
      so `https://<domain>/api/ingest/camera-x/<secret>` is reachable from the
      cameras. Verify with the camera's own HTTP POST test button.
- [ ] **Tunnel you control** — e.g. a small relay VM at the site maintaining a
      reverse tunnel to the cloud stack.

Then:

- [ ] Configure each camera's HTTP POST / alarm upload target (LPR **and**
      vehicle counting settings) to the ingest URL.
- [ ] Restrict access to nginx access logs — ingest URLs contain camera secrets
      (known, accepted risk I-14 in `SECURITY.md`).
- [ ] Confirm data arrives: the dashboard "Live" dot turns green and the
      counting card / history chart start filling.

## 6. Data, backups and retention

- [ ] Daily database dump:

```bash
docker compose exec -T db pg_dump -U "$POSTGRES_USER" "$POSTGRES_DB" > backup-$(date +%F).sql
```

- [ ] Daily snapshots volume backup:

```bash
docker run --rm -v ias-traffic_snapshots:/data -v "$PWD":/backup alpine \
    tar czf /backup/snapshots-$(date +%F).tar.gz -C /data .
```

- [ ] Retention (counts and events + their images), e.g. keep 90 days:

```bash
30 3 * * * cd /opt/ias-traffic && docker compose exec -T backend \
    flask --app wsgi prune-events --days 90
```

- [ ] Size the disk for snapshots (a 1080p JPEG per detection is ~100–300 KB;
      budget from the expected detections/day × retention days).
- [ ] Store backups off-host and test a restore once.

## 7. Monitoring and maintenance

- [ ] Uptime check on `GET /api/health` (returns `{"status":"ok"}` when the
      database is reachable).
- [ ] Watch `docker compose logs -f backend` for `security:` / `audit:` lines.
- [ ] Monthly: `docker compose build --pull && docker compose up -d`, then
      re-run the vulnerability scans (commands in `SECURITY.md`).
- [ ] Residual risk to track: the backend base image currently reports ~45
      Debian OS findings with no upstream fix yet (44 `affected` + 1
      `fix_deferred`; no CRITICAL). They are mitigated by the hardened runtime
      (non-root, all capabilities dropped, read-only root filesystem) — revisit
      monthly.
- [ ] After rotating any camera secret, update the camera configuration too;
      after rotating `JWT_SECRET`, all sessions are invalidated (expected).

## 8. Post-deploy smoke test

- [ ] Log in as the admin account.
- [ ] Simulate ingest (from a machine that can reach the domain):

```bash
python3 scripts/simulate_camera.py \
    --url https://<domain>/api/ingest/<camera-key>/<secret>
python3 scripts/simulate_camera.py --mode counting \
    --url https://<domain>/api/ingest/<camera-key>/<secret>
```

- [ ] Confirm the event appears in the detection history and the counting card
      increases.
- [ ] Confirm the counting history chart draws bars for the current range.
- [ ] Check `docker compose ps` — all three services healthy.

## 9. Updating an existing deployment

```bash
cd /opt/ias-traffic
git pull
docker compose up -d --build      # rebuilds images; migrations auto-apply on start
docker compose logs backend | grep "Running upgrade"
```

One-off cleanup after upgrading from a build older than the counting-ingest
fix — remove detection rows that were created from counting payloads (they have
no plate, no vehicle type and no snapshot, and show as date-only rows):

```bash
docker compose exec -T backend flask --app wsgi prune-junk-events --dry-run
docker compose exec -T backend flask --app wsgi prune-junk-events
```

Configuration notes for this feature:

- Counting counters are cumulative and reset at midnight on the camera; the
  backend stores per-interval deltas, so the dashboard always shows per-period
  counts. The current card therefore starts from the next samples after
  deploy (it never shows the camera's running total).
- `COUNTING_STORE_SNAPSHOTS` (default `false`): counting uploads can carry a
  ~0.5 MB snapshot every few seconds — leave it off unless you need those
  frames on disk.
- If the camera posts very frequently, check its counting upload interval
  setting; unchanged counter sets are skipped server-side either way.
