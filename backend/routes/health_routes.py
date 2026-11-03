"""Liveness/readiness probe used by Docker and compose healthchecks."""

from flask import Blueprint, jsonify
from sqlalchemy import text

from extensions import db

bp = Blueprint("health", __name__, url_prefix="/api")


@bp.get("/health")
def health():
    try:
        db.session.execute(text("SELECT 1"))
    except Exception:  # pragma: no cover - only hit when the DB is down
        response = jsonify({"status": "error", "database": "unreachable"})
        response.status_code = 503
        return response

    return jsonify({"status": "ok", "database": "reachable"})
