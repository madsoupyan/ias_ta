"""Camera registry, synced from environment configuration."""

from extensions import db
from utils import utcnow


class Camera(db.Model):
    __tablename__ = "cameras"

    id = db.Column(db.Integer, primary_key=True)
    key = db.Column(db.String(64), unique=True, nullable=False, index=True)
    name = db.Column(db.String(120), nullable=False)
    is_active = db.Column(db.Boolean, nullable=False, default=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)
    updated_at = db.Column(db.DateTime, nullable=False, default=utcnow, onupdate=utcnow)

    events = db.relationship(
        "VehicleEvent",
        back_populates="camera",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )

    def to_dict(self, latest_event=None):
        return {
            "key": self.key,
            "name": self.name,
            "is_active": self.is_active,
            "latest_event": latest_event,
        }

    def __repr__(self):
        return f"<Camera {self.key}>"
