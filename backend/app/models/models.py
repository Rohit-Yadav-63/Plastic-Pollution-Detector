"""
SQLAlchemy ORM Models for PlastiScan AI (MySQL & SQLite compatible)
"""

from sqlalchemy import Column, DateTime, Float, ForeignKey, Integer, String, Text, func
from sqlalchemy.dialects.mysql import LONGTEXT
from sqlalchemy.orm import declarative_base, relationship

Base = declarative_base()

# Base64 annotated images can exceed MySQL's 64 KB TEXT limit; use LONGTEXT on MySQL.
LongTextType = Text().with_variant(LONGTEXT, "mysql")


class AnalysisRecord(Base):
    """Stores each analyzed image summary, severity score, and annotated visual."""

    __tablename__ = "analyses"

    id = Column(String(64), primary_key=True, index=True)
    file_name = Column(String(255), nullable=False)
    analyzed_at = Column(String(64), nullable=False)
    mode = Column(String(32), nullable=False, default="yolov8")
    severity_score = Column(Integer, nullable=False)
    severity_label = Column(String(16), nullable=False)
    average_confidence = Column(Float, nullable=False, default=0.0)
    total_detections = Column(Integer, nullable=False, default=0)
    area_density = Column(Float, nullable=False, default=0.0)
    category_counts = Column(Text, nullable=False, default="{}")
    detections_json = Column(LongTextType, nullable=False, default="[]")
    annotated_image = Column(LongTextType, nullable=True)
    report_json = Column(LongTextType, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    detection_items = relationship(
        "DetectionRecord",
        back_populates="analysis",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )


class DetectionRecord(Base):
    """Normalized per-object detection rows for relational analytics in MySQL."""

    __tablename__ = "detections"

    id = Column(Integer, primary_key=True, autoincrement=True)
    analysis_id = Column(
        String(64),
        ForeignKey("analyses.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    detection_uid = Column(String(32), nullable=False)
    category = Column(String(64), nullable=False, index=True)
    raw_category = Column(String(64), nullable=False)
    confidence = Column(Float, nullable=False)
    box_x = Column(Float, nullable=False)
    box_y = Column(Float, nullable=False)
    box_width = Column(Float, nullable=False)
    box_height = Column(Float, nullable=False)

    analysis = relationship("AnalysisRecord", back_populates="detection_items")
