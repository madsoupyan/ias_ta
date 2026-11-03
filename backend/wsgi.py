"""Application factory and WSGI entrypoint.

Gunicorn runs ``wsgi:app``; the Flask CLI (``flask --app wsgi``) uses the same
factory for migrations and maintenance commands.
"""

import logging
import sys

from flask import Flask, jsonify
from werkzeug.exceptions import HTTPException
from werkzeug.middleware.proxy_fix import ProxyFix

from config import Config
from extensions import db, migrate
from routes import register_blueprints


def create_app(config_object=Config, **overrides):
    app = Flask(__name__)
    app.config.from_object(config_object)

    if overrides:
        app.config.update(overrides)

    if not app.config.get("TESTING"):
        jwt_secret = app.config.get("JWT_SECRET") or ""
        if not jwt_secret:
            raise RuntimeError(
                "JWT_SECRET is not configured. Set it in .env (see .env.example)."
            )
        if len(jwt_secret.encode("utf-8")) < 32:
            raise RuntimeError(
                "JWT_SECRET must be at least 32 bytes (RFC 7518). "
                "Generate one with: python3 -c \"import secrets; "
                "print(secrets.token_urlsafe(48))\""
            )

    # Trust the reverse proxy / load balancer that terminates TLS in front of
    # the frontend container so redirects and request metadata stay correct.
    app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1, x_port=1)

    _configure_logging(app)

    db.init_app(app)
    migrate.init_app(app, db)

    register_blueprints(app)
    _register_error_handlers(app)
    _register_response_headers(app)

    from seed import register_cli

    register_cli(app)

    return app


def _configure_logging(app):
    """Route application logs (including security/audit events) to stderr.

    Gunicorn only wires up its own loggers, so Flask's app logger is given an
    explicit stderr handler; without this, ``logger.info`` security events
    would be silently dropped in production.
    """
    level_name = str(app.config.get("LOG_LEVEL", "INFO")).upper()
    level = getattr(logging, level_name, logging.INFO)

    if app.config.get("TESTING"):
        app.logger.setLevel(logging.DEBUG)
        return

    handler = logging.StreamHandler(sys.stderr)
    handler.setFormatter(
        logging.Formatter("[%(asctime)s] %(levelname)s %(name)s: %(message)s")
    )
    handler.setLevel(level)

    app.logger.handlers = [handler]
    app.logger.setLevel(level)
    app.logger.propagate = False


def _register_response_headers(app):
    @app.after_request
    def _apply_default_cache_headers(response):
        """Authenticated, data-bearing JSON must never be stored by caches."""
        if response.mimetype == "application/json" and not response.cache_control.no_store:
            response.cache_control.no_store = True
        return response


def _register_error_handlers(app):
    @app.errorhandler(413)
    def payload_too_large(_error):
        response = jsonify(
            {
                "code": "PAYLOAD_TOO_LARGE",
                "message": "The request payload exceeds the allowed size.",
            }
        )
        response.status_code = 413
        return response

    @app.errorhandler(404)
    def not_found(_error):
        response = jsonify({"code": "NOT_FOUND", "message": "Resource not found."})
        response.status_code = 404
        return response

    @app.errorhandler(405)
    def method_not_allowed(_error):
        response = jsonify(
            {"code": "METHOD_NOT_ALLOWED", "message": "HTTP method not allowed."}
        )
        response.status_code = 405
        return response

    @app.errorhandler(HTTPException)
    def http_exception(error):
        response = jsonify(
            {
                "code": error.name.upper().replace(" ", "_"),
                "message": error.description or "Request failed.",
            }
        )
        response.status_code = error.code or 500
        return response

    @app.errorhandler(Exception)
    def internal_error(error):
        app.logger.exception("Unhandled application error: %s", error)
        db.session.rollback()
        response = jsonify(
            {"code": "INTERNAL_ERROR", "message": "An unexpected error occurred."}
        )
        response.status_code = 500
        return response


app = create_app()
