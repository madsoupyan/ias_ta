"""Traffic events ingested from Milesight TrafficX cameras."""

from sqlalchemy import BigInteger, Index, Integer

from extensions import db
from utils import utcnow


class VehicleEvent(db.Model):
    __tablename__ = "vehicle_events"

    # BigInteger on PostgreSQL, plain Integer on SQLite (keeps autoincrement
    # working for the test suite).
    id = db.Column(BigInteger().with_variant(Integer, "sqlite"), primary_key=True)

    camera_id = db.Column(
        db.Integer,
        db.ForeignKey("cameras.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    # Camera-reported event time (naive, camera local time as sent) plus the
    # raw millisecond string exactly as received.
    event_time = db.Column(db.DateTime, nullable=True)
    time_msec = db.Column(db.String(40), nullable=True)

    # Raw camera payload fields.
    device = db.Column(db.String(120), nullable=True)
    plate = db.Column(db.String(64), nullable=True, index=True)
    plate_type = db.Column(db.String(64), nullable=True)  # payload "type"
    speed = db.Column(db.String(32), nullable=True)
    direction = db.Column(db.String(64), nullable=True)
    detection_region = db.Column(db.String(64), nullable=True)
    region = db.Column(db.String(120), nullable=True)
    # Real-time ANPR payloads carry the counting region as "lane_no." plus an
    # optional custom name; legacy LPR payloads have neither.
    lane_index = db.Column(db.Integer, nullable=True)
    lane_name = db.Column(db.String(120), nullable=True)
    resolution_width = db.Column(db.Integer, nullable=True)
    resolution_height = db.Column(db.Integer, nullable=True)
    coordinate_x1 = db.Column(db.Integer, nullable=True)
    coordinate_y1 = db.Column(db.Integer, nullable=True)
    coordinate_x2 = db.Column(db.Integer, nullable=True)
    coordinate_y2 = db.Column(db.Integer, nullable=True)
    confidence = db.Column(db.String(32), nullable=True)
    plate_color = db.Column(db.String(64), nullable=True)
    vehicle_type = db.Column(db.String(64), nullable=True)
    vehicle_color = db.Column(db.String(64), nullable=True)
    vehicle_brand = db.Column(db.String(120), nullable=True)  # payload "Vehicle Brand"

    # Relative paths of stored JPEG snapshots (files live on the snapshot volume).
    plate_image_path = db.Column(db.String(500), nullable=True)
    full_image_path = db.Column(db.String(500), nullable=True)

    # Server-side receive time (naive UTC).
    received_at = db.Column(db.DateTime, nullable=False, default=utcnow)

    camera = db.relationship("Camera", back_populates="events")

    __table_args__ = (
        Index("ix_vehicle_events_camera_time", "camera_id", "event_time", "id"),
    )

    def __repr__(self):
        return f"<VehicleEvent {self.id} {self.plate} @{self.camera_id}>"
