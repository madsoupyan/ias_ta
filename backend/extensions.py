"""Shared Flask extension instances.

Kept in a dedicated module to avoid circular imports between the app factory,
models and services.
"""

from flask_migrate import Migrate
from flask_sqlalchemy import SQLAlchemy

db = SQLAlchemy()
migrate = Migrate()
