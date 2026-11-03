# ---------------------------------------------------------------------------
# Base stage: dependencies + application (pip stays available here so the
# test/dev images can derive from it: `docker build --target base`).
# ---------------------------------------------------------------------------
FROM python:3.12-slim AS base

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

# Run the application as an unprivileged user. The snapshot directory is
# created here (owned by `app`) so fresh named volumes inherit the ownership.
RUN groupadd --system --gid 10001 app \
    && useradd --system --uid 10001 --gid app --home-dir /app --shell /usr/sbin/nologin app \
    && mkdir -p /data/snapshots \
    && chown -R app:app /data

WORKDIR /app

COPY requirements.txt ./
RUN pip install --no-cache-dir --upgrade pip \
    && pip install --no-cache-dir -r requirements.txt

COPY . .

RUN chmod +x entrypoint.sh \
    && chown -R app:app /app

USER app

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=30s --retries=5 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/api/health', timeout=3)"

ENTRYPOINT ["./entrypoint.sh"]


# ---------------------------------------------------------------------------
# Production stage (default target): remove pip and its bundled vendor
# packages. Nothing at runtime needs pip, and dropping it removes an entire
# category of build-tooling CVEs (pip vendors its own urllib3/msgpack/...).
# ---------------------------------------------------------------------------
FROM base AS production

USER root

RUN python -m pip uninstall -y pip \
    && rm -rf /usr/local/lib/python3.12/site-packages/pip \
              /usr/local/lib/python3.12/site-packages/pip-*.dist-info

USER app
