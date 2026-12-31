"""Road violation alerts reported by Milesight TrafficX cameras.

The camera's violation payload schema is not confirmed yet, so alerts store a
best-effort mapping of the common fields plus the raw JSON exactly as
received; the parsing can be tightened once a real capture is available.
"""

from sqlalchemy import BigInteger, Index, Integer

from extensions import db
from utils import utcnow


class RoadViolationAlert(db.Model):
    __tablename__ = "road_violation_alerts"

    id = db.Column(BigInteger().with_variant(Integer, "sqlite"), primary_key=True)

    # Nullable so test/interim alerts do not require a registered camera.
    camera_id = db.Column(
        db.Integer,
        db.ForeignKey("cameras.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )

    # Camera-reported event time (naive, camera local time as sent).
    event_time = db.Column(db.DateTime, nullable=True)
    event_type = db.Column(db.String(64), nullable=True)
    violation_type = db.Column(db.String(120), nullable=True)
    plate = db.Column(db.String(64), nullable=True, index=True)

    # Camera lane (index as sent + optional custom name); the dashboard lane
    # label is derived from CAMERA_x_LANES at serialization time.
    lane_index = db.Column(db.Integer, nullable=True)
    lane_name = db.Column(db.String(120), nullable=True)

    # Raw payload exactly as received (JSON, truncated), kept while the real
    # violation schema is unconfirmed.
    raw_payload = db.Column(db.Text, nullable=True)

    # Resolution bookkeeping: ``resolved_by`` holds the account username.
    resolved = db.Column(db.Boolean, nullable=False, default=False, index=True)
    resolved_by = db.Column(db.String(64), nullable=True)
    resolved_at = db.Column(db.DateTime, nullable=True)

    received_at = db.Column(db.DateTime, nullable=False, default=utcnow)

    camera = db.relationship("Camera")

    __table_args__ = (
        Index("ix_road_violation_alerts_resolved_id", "resolved", "id"),
        Index("ix_road_violation_alerts_received_at", "received_at"),
    )

    def __repr__(self):
        return (
            f"<RoadViolationAlert {self.id} plate={self.plate} "
            f"resolved={self.resolved}>"
        )
