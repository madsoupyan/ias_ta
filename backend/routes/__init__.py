"""Route blueprints."""

from .alert_routes import bp as alert_bp
from .auth_routes import bp as auth_bp
from .camera_routes import bp as camera_bp
from .counting_routes import bp as counting_bp
from .event_routes import bp as event_bp
from .health_routes import bp as health_bp
from .ingest_routes import bp as ingest_bp
from .user_routes import bp as user_bp


def register_blueprints(app):
    app.register_blueprint(health_bp)
    app.register_blueprint(auth_bp)
    app.register_blueprint(ingest_bp)
    app.register_blueprint(alert_bp)
    app.register_blueprint(camera_bp)
    app.register_blueprint(counting_bp)
    app.register_blueprint(event_bp)
    app.register_blueprint(user_bp)
