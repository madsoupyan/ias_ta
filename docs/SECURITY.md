# Security Audit & Hardening — iAS Traffic Analysis

**Version:** 1.0 · **Date:** 2026-11-02 · **Scope:** backend (Flask), frontend
(Vue/nginx), Docker images, compose configuration, dependencies.

This document records the security audit that was performed before the public
deployment, the remediation that followed, and the residual risk that is
knowingly accepted. Re-run the checks in
[Reproducing the checks](#reproducing-the-checks) whenever the stack or its
dependencies change, and at least monthly.

---

## 1. Executive summary

The application-level controls (authentication, authorization, CSRF, CORS,
injection handling, upload handling, upload-path traversal) passed every live
test. The audit found **one critical issue (a reused JWT signing key that was
provably exploitable), several high-severity dependency/credential/base-image
issues, and medium hardening gaps** — all of which have been remediated, except
for backend OS libraries for which Debian has not yet shipped fixes (see
[Residual risk](#5-residual-risk--accepted-items)).

| # | Severity | Finding | Status |
|---|----------|---------|--------|
| C-1 | Critical | JWT signing key reused the previous camera URL secret (offline admin-token forgery demonstrated) | **Fixed** — secrets rotated |
| H-2 | High | 24 known CVEs in `PyJWT 2.9.0` + `Flask 3.0.3` (pip-audit) | **Fixed** — `PyJWT 2.15.1`, `Flask 3.1.3`; scans clean |
| H-3 | High | Stale base images with unfixed OS CVEs (frontend: 60 incl. 3 critical) | **Fixed** — nginx `stable-alpine` + `apk upgrade` → 0 findings; backend OS items pending upstream (residual) |
| H-4 | High | Weak admin password + placeholder Postgres password | **Fixed** — all credentials rotated |
| M-5 | Medium | No rate limiting on login/ingest | **Fixed** — nginx rate-limit zones, JSON 429 |
| M-6 | Medium | Account enumeration via distinct lockout/disabled responses | **Fixed** — generic 401, real reason only in logs |
| M-7 | Medium | `.env` world-readable (0664) | **Fixed** — mode `0600` |
| M-8 | Medium | No security audit trail (failed logins, user changes) | **Fixed** — `security:` / `audit:` logs |
| L-9 | Low | Authenticated API responses cacheable | **Fixed** — `Cache-Control: no-store` |
| L-10 | Low | nginx version disclosure; 413 returned HTML | **Fixed** — `server_tokens off`, JSON error pages |
| L-11 | Low | Containers ran as root without hardening | **Fixed** — non-root backend, `cap_drop`, `no-new-privileges`, read-only rootfs |
| L-12 | Low | Missing HSTS header | **Fixed** — emitted by nginx (effective over TLS) |
| L-13 | Low | Dev host exposes FTP/SMB/RTSP/RTMP on all interfaces | **Guidance** — do not expose this host; use a dedicated VPS |
| I-14 | Info | Camera secrets appear in nginx access logs (URL-based ingest scheme) | **Accepted** — restrict log access, rotate on exposure |
| I-15 | Info | No data retention → unbounded disk growth | **Fixed** — `flask prune-events` command |

---

## 2. Findings and remediation detail

### C-1 — JWT signing key reused a leaked camera secret (Critical) — Fixed

The `JWT_SECRET` in `.env` was identical to the value previously used as the
shared camera URL secret (`…/api/ingest/cam1/<secret>`), which had been
transmitted in URLs and therefore appeared in nginx access logs. During the
audit a token was signed offline with that key and accepted by the live API as
the administrator (`GET /api/users` → 200), proving full account forgery.

Remediation:
- `JWT_SECRET` rotated to a fresh 64-character `secrets.token_urlsafe(48)`.
- Startup now enforces a **minimum 32-byte** JWT secret (RFC 7518) — see
  `backend/wsgi.py`.
- Camera secrets and the JWT secret must always be distinct; never reuse a
  secret that appears in a URL.

### H-2 — Dependency vulnerabilities (High) — Fixed

`pip-audit` reported 24 advisories across `PyJWT 2.9.0` (21) and
`Flask 3.0.3` (1). Upgraded to `PyJWT 2.15.1` and `Flask 3.1.3`; `pip-audit`
now reports **no known vulnerabilities**. `npm audit` reports **0** (frontend
runtime only ships Vue).

### H-3 — Base images and OS packages (High) — Fixed / partly residual

- **Frontend:** the pinned `nginx:1.27-alpine` dated from April 2025 and carried
  60 HIGH/CRITICAL findings. Switched to `nginx:stable-alpine` (1.30.6-alpine,
  current) plus `apk upgrade --no-cache` in the production stage → **0 findings**.
- **Backend:** base refreshed to the current `python:3.12-slim`. The remaining
  Debian findings are OS libraries with **no upstream fix available yet**
  (44 × `affected`, 1 × `fix_deferred`; no CRITICAL) and are largely one
  `util-linux` source package. They are mitigated by the hardened runtime
  (see L-11) — see Residual risk.

### H-4 — Credentials (High) — Fixed

- `ADMIN_PASSWORD` rotated to a 20-character random value; the previous value
  was a weak, guessable string (deliberately not recorded here). Existing
  sessions were revoked on rotation.
- `POSTGRES_PASSWORD` rotated (new value set on the database role and in
  `.env`; PostgreSQL is not reachable from outside the compose network).
- `.env` permissions set to `0600`.

### M-5 — Rate limiting (Medium) — Fixed

nginx now throttles the abuse-prone endpoints (JSON `429` on limit):

| Endpoint | Zone | Rate | Burst |
|----------|------|------|-------|
| `/api/auth/login` | `login_zone` | 10 req/min per client | 5 (nodelay) |
| `/api/ingest/` | `ingest_zone` | 30 req/s per client | 60 (nodelay) |

Account-level lockout (5 failures → 15-minute lock) remains as the second
layer. **Behind a load balancer:** configure `set_real_ip_from <proxy>` +
`real_ip_header X-Forwarded-For` so clients are limited individually (see the
comment at the top of `frontend/nginx.conf`).

### M-6 — Account enumeration (Medium) — Fixed

The login endpoint previously returned `423 ACCOUNT_LOCKED` and
`403 ACCOUNT_DISABLED`, letting an attacker confirm account existence. It now
returns a uniform `401 INVALID_CREDENTIALS` for unknown, disabled and locked
accounts (with equalized CPU time), while logging the real reason server-side.
Covered by unit tests `test_login_locks_account_after_repeated_failures` and
`test_disabled_account_login_is_generic`.

### M-7 / M-8 — Secrets handling and audit trail (Medium) — Fixed

- `.env` chmod `0600`; still git-ignored. Use a secrets manager for cloud
  deployments.
- Structured security logging (to stderr, captured by `docker compose logs`):

```
security: login succeeded for 'admin' (ip=…)
security: failed login for 'admin' (ip=…)
security: account 'x' locked for 15 minutes after 5 failed attempts (ip=…)
security: login rejected for 'x' from … (account locked|disabled)
security: refresh token reuse detected for user_id=… ; all sessions revoked
audit: user 'x' (role=viewer) created by 'admin' (ip=…)
audit: user 'x' updated by 'admin' (fields=…, ip=…)
audit: user 'x' deleted by 'admin' (ip=…)
```

### L-9 … L-12 — Response and container hardening (Low) — Fixed

- `Cache-Control: no-store` on all JSON API responses (`backend/wsgi.py`);
  snapshot images keep `private, max-age` with ETag/304 revalidation.
- `server_tokens off`; 413/429 return JSON.
- Backend runs as unprivileged UID 10001 with a read-only root filesystem,
  `cap_drop: ALL`, `no-new-privileges`, and pip removed from the image
  (eliminates pip's bundled vendor CVEs).
- Frontend and PostgreSQL containers run with `cap_drop: ALL` plus only the
  capabilities each server actually needs, `no-new-privileges`, and read-only
  root filesystems (writable state via tmpfs).
- HSTS (`max-age=31536000`) is emitted by nginx; it is only honoured over
  HTTPS, i.e. once your TLS proxy is in front. Extend with `includeSubDomains`
  if the whole domain is HTTPS-only.

### I-14 — Camera secrets in access logs (Info) — Accepted

The ingest scheme places the camera secret in the URL path, so it appears in
nginx access logs (this is inherent to the scheme you selected). Mitigations:
restrict log access, ship logs to a controlled location, and rotate a camera
secret (in `.env` **and** the camera configuration) if a log leaks. The
camera secret is compared in constant time and cannot be guessed at practical
cost (32+ character URL-safe strings).

### I-15 — Retention (Info) — Fixed

New maintenance command (also usable in cron):

```bash
# Preview
docker compose exec -T backend flask --app wsgi prune-events --days 90 --dry-run
# Delete events (rows + snapshot files) older than 90 days
docker compose exec -T backend flask --app wsgi prune-events --days 90
```

---

## 3. Verified security controls (live tests, 2026-11-02)

All of the following were executed against the running stack and passed:

| Area | Test | Result |
|------|------|--------|
| JWT | Expired token, wrong-secret token, `alg=none`, refresh-token-as-access | `401` (rejected) |
| JWT | Minimum key length enforced at startup (32 bytes) | enforced |
| Authorization | Viewer → admin APIs (`/api/users`) | `403` |
| Authorization | Role claim forged in signed token (DB role wins) | `403` |
| Sessions | Disabled user's existing access token | `401 ACCOUNT_INACTIVE` |
| Sessions | Refresh-token rotation + replay (theft) detection | replay `401`, sessions revoked |
| Cookie | `HttpOnly; Secure; SameSite=Strict; Path=/api/auth` | verified |
| CSRF | Refresh/logout without `X-Requested-With` | `400` |
| CORS | Preflight + cross-origin POST from foreign origin | no `Access-Control-Allow-Origin` |
| Login | 5 failures → lockout; wrong credentials/locked/disabled/unknown | uniform `401`, lockout enforced |
| Login | Rate limit (nginx) | 6th rapid attempt → JSON `429` |
| Ingest | Wrong secret / unknown camera / wrong content-type / missing fields | `401` / `404` / `415` / `400` |
| Ingest | Oversized body (13 MB) | JSON `413` |
| Ingest | SQL injection + XSS payload in plate field | stored as data; DB unaffected; Vue escapes output |
| Files | Path traversal on snapshot endpoint (raw + percent-encoded) | no file disclosure |
| Files | Snapshot endpoint without auth | `401`; authenticated responses `private`, ETag/304 |
| Headers | CSP, X-Frame-Options, nosniff, Referrer-Policy, HSTS, no `Server` version | verified |
| Cache | Authenticated JSON responses | `Cache-Control: no-store` |
| Runtime | Backend UID 10001, read-only rootfs, no capabilities, no pip | verified |
| Logging | Failed/successful login and user-management audit lines | verified |

XSS/injection notes: the frontend renders all camera data through Vue
interpolation (no `v-html`/`innerHTML` anywhere) and the CSP forbids inline
scripts.

---

## 4. Post-remediation scan results

| Target | Before | After |
|--------|--------|-------|
| Python packages (`pip-audit`) | 24 advisories (PyJWT 21, Flask 1) | **0** |
| Python packages (Trivy) | PyJWT 6 incl. 1 critical; pip-vendored 5 | **0** |
| Frontend image (Trivy, HIGH/CRIT) | 60 (3 critical) | **0** |
| Backend image OS (Trivy, HIGH/CRIT) | 45 (no critical) | 45 — no upstream fix yet (see below) |
| npm (`npm audit`) | 0 | **0** |

Commands used:

```bash
# Python dependencies
docker run --rm --entrypoint sh -v "$PWD/backend:/app:ro" -w /app \
  ias-traffic-backend:dev -c "pip install -q pip-audit && pip-audit -r requirements.txt"

# npm
docker run --rm -v "$PWD/frontend:/app:ro" -w /app node:24-alpine npm audit

# Container images
docker run --rm -v /var/run/docker.sock:/var/run/docker.sock aquasec/trivy:latest \
  image --severity HIGH,CRITICAL ias-traffic-backend ias-traffic-frontend
```

---

## 5. Residual risk & accepted items

1. **Backend Debian OS libraries (45 HIGH, no CRITICAL, no fixes available
   upstream yet).** Mostly one `util-linux` source package. They are not
   remotely reachable through the application, and the container is
   unprivileged, read-only, capability-free, with no shell tooling exposed.
   **Action:** rebuild the backend image monthly (`docker compose build --pull
   backend && docker compose up -d backend`) and re-scan; the findings will
   clear as Debian ships fixes.
2. **Frontend base image drift.** `apk upgrade` clears currently-fixed CVEs at
   build time, but new CVEs can appear between rebuilds. Rebuild monthly.
3. **Rate limiting keyed on the direct peer.** Behind a load balancer, add
   `set_real_ip_from`/`real_ip_header` in nginx (comment included in
   `frontend/nginx.conf`).
4. **No second factor (2FA).** Out of scope for v1; consider TOTP if the
   dashboard becomes internet-facing with more users.
5. **Camera secret exposure in access logs** (I-14) — accepted with the
   mitigations listed above.
6. **CSP allows `'unsafe-inline'` for styles only** (required by Vue style
   bindings); scripts remain `'self'` only.

---

## 6. Public-hosting checklist

- [ ] Terminate TLS at your proxy/load balancer (TLS 1.2+); keep
      `COOKIE_SECURE=true` (default). Do not expose port 8080 over plain HTTP
      to the internet.
- [ ] Add HSTS at the TLS layer if the proxy does not forward the header
      (nginx already emits it).
- [ ] Configure `set_real_ip_from` in nginx so rate limits see real clients.
- [ ] Rotate every secret in `.env` before go-live; store secrets in a manager,
      never in git. Regenerate with
      `python3 -c "import secrets; print(secrets.token_urlsafe(48))"`.
- [ ] Change camera secrets if they have ever been shared or logged.
- [ ] Schedule `prune-events` (cron) and monitor disk usage.
- [ ] Back up PostgreSQL and the snapshot volume (see README).
- [ ] Ship logs (JSON or text) to a controlled store; watch for
      `security:`/`audit:` lines.
- [ ] Rebuild images monthly (`docker compose build --pull`) and re-run the
      scans above.
- [ ] Never expose the development host directly — it runs unrelated services
      (FTP/SMB/RTSP/RTMP) on all interfaces.

---

## 7. Reproducing the checks

```bash
# Backend unit/integration tests (23)
cd backend
docker build --target base -t ias-traffic-backend:dev .
docker run --rm --user "$(id -u):$(id -g)" --entrypoint sh \
  -v "$PWD:/app" -w /app ias-traffic-backend:dev \
  -c "pip install -q --root-user-action=ignore -r requirements-dev.txt && python -m pytest -q"

# Live sanity: generic login errors + rate limit
for i in $(seq 1 8); do
  curl -s -o /dev/null -w "%{http_code} " \
    -H "Content-Type: application/json" \
    -d '{"username":"probe","password":"wrong"}' \
    http://localhost:8080/api/auth/login
done; echo   # expect a run of 401s then 429s

# Security log
docker compose logs backend | grep -E "security:|audit:"
```

---

## 8. Change log

| Date | Change |
|------|--------|
| 2026-11-02 | Initial audit performed; C-1…L-15 remediated as described; secrets rotated (JWT, admin, PostgreSQL); docs added. |
