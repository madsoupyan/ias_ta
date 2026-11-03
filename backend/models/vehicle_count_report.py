"""Vehicle counting reports uploaded by Milesight cameras.

Milesight's vehicle-counting HTTP POST sends periodic window reports
(``start_counting_time`` -> ``end_counting_time``) with one entry per lane
plus a camera-total row. Raw lane entries are stored as received; the global
lane numbering (LANE_1..LANE_5) is applied at query time using the
``CAMERA_x_LANES`` configuration.
"""

from sqlalchemy import BigInteger, Index, Integer, UniqueConstraint

from extensions import db
from utils import utcnow


class VehicleCountReport(db.Model):
    __tablename__ = "vehicle_count_reports"

    id = db.Column(BigInteger().with_variant(Integer, "sqlite"), primary_key=True)
    camera_id = db.Column(
        db.Integer,
        db.ForeignKey("cameras.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    report_time = db.Column(db.DateTime, nullable=False)
    window_start = db.Column(db.DateTime, nullable=True)
    # Deduplication anchor: the counting window end, falling back to the
    # report time when the camera omits it. Camera retries of the same window
    # are ignored (idempotent ingest).
    window_end = db.Column(db.DateTime, nullable=False)

    # "window"     -- the payload reported counts for a start..end window
    # "cumulative" -- the payload reported the camera's running counters
    #                 (Milesight's real-time counting format); lane rows store
    #                 per-interval deltas normalized at ingest time.
    count_mode = db.Column(db.String(16), nullable=False, default="window")

    event_type = db.Column(db.String(64), nullable=True)
    device_name = db.Column(db.String(120), nullable=True)
    mac_address = db.Column(db.String(32), nullable=True)
    serial_number = db.Column(db.String(64), nullable=True)
    gps_latitude = db.Column(db.String(32), nullable=True)
    gps_longitude = db.Column(db.String(32), nullable=True)
    snapshot_path = db.Column(db.String(500), nullable=True)

    received_at = db.Column(db.DateTime, nullable=False, default=utcnow)

    camera = db.relationship("Camera")
    lanes = db.relationship(
        "VehicleCountLaneCount",
        back_populates="report",
        cascade="all, delete-orphan",
        passive_deletes=True,
        order_by="VehicleCountLaneCount.lane_index",
    )

    __table_args__ = (
        UniqueConstraint("camera_id", "window_end", name="uq_count_report_camera_window"),
        Index("ix_vehicle_count_reports_window_end", "window_end"),
        Index("ix_vehicle_count_reports_camera_window", "camera_id", "window_end"),
    )

    def __repr__(self):
        return f"<VehicleCountReport {self.id} camera={self.camera_id} end={self.window_end}>"


class VehicleCountLaneCount(db.Model):
    __tablename__ = "vehicle_count_lane_counts"

    VEHICLE_TYPES = (
        "car",
        "motorbike",
        "bus",
        "truck",
        "van",
        "suv",
        "fire_engine",
        "ambulance",
        "bicycle",
        "other",
    )

    id = db.Column(db.Integer, primary_key=True)
    report_id = db.Column(
        db.Integer,
        db.ForeignKey("vehicle_count_reports.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    # Lane index exactly as sent by the camera (lane_1 -> 1) and its optional
    # custom display name.
    lane_index = db.Column(db.Integer, nullable=False)
    lane_name = db.Column(db.String(120), nullable=True)

    # Normalized per-interval counts (for cumulative samples this is the
    # delta against the previous sample; a value drop counts as a camera-side
    # counter reset and contributes its full new value).
    total_vehicle = db.Column(db.Integer, nullable=False, default=0)

    # Cumulative-mode samples keep the camera's raw odometer reading so the
    # next sample's delta can be computed (raw_total for quick queries,
    # raw_counts as JSON for the full per-type counter set).
    raw_total = db.Column(db.Integer, nullable=True)
    raw_counts = db.Column(db.Text, nullable=True)

    car = db.Column(db.Integer, nullable=False, default=0)
    motorbike = db.Column(db.Integer, nullable=False, default=0)
    bus = db.Column(db.Integer, nullable=False, default=0)
    truck = db.Column(db.Integer, nullable=False, default=0)
    van = db.Column(db.Integer, nullable=False, default=0)
    suv = db.Column(db.Integer, nullable=False, default=0)
    fire_engine = db.Column(db.Integer, nullable=False, default=0)
    ambulance = db.Column(db.Integer, nullable=False, default=0)
    bicycle = db.Column(db.Integer, nullable=False, default=0)
    other = db.Column(db.Integer, nullable=False, default=0)

    report = db.relationship("VehicleCountReport", back_populates="lanes")

    __table_args__ = (
        UniqueConstraint("report_id", "lane_index", name="uq_count_lane_report_index"),
    )

    def __repr__(self):
        return f"<VehicleCountLaneCount report={self.report_id} lane={self.lane_index}>"
