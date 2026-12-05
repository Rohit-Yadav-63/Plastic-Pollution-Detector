"""
SQLAlchemy Database Engine & Persistence Layer (MySQL primary + SQLite local fallback)
"""

import json
import logging
from contextlib import contextmanager
from typing import Any, Dict, Generator, List, Optional

from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from ..config import SQLITE_DB_PATH, settings
from ..models.models import AnalysisRecord, Base, DetectionRecord

logger = logging.getLogger(__name__)

# Preserved for backwards-compatible diagnostics/tests
DB_PATH = SQLITE_DB_PATH

_engine: Optional[Engine] = None
_SessionLocal: Optional[sessionmaker] = None
_active_backend: str = "uninitialized"


def _create_sqlalchemy_engine(url: str) -> Engine:
    if url.startswith("sqlite"):
        SQLITE_DB_PATH.parent.mkdir(parents=True, exist_ok=True)
        return create_engine(
            url,
            connect_args={"check_same_thread": False},
            future=True,
        )
    return create_engine(
        url,
        pool_pre_ping=True,
        pool_recycle=3600,
        pool_size=5,
        max_overflow=10,
        future=True,
    )


def _ensure_engine() -> Engine:
    """Initialize SQLAlchemy engine, falling back to SQLite if MySQL is unreachable and STRICT_MYSQL is false."""
    global _engine, _SessionLocal, _active_backend
    if _engine is not None:
        return _engine

    target_url = settings.DATABASE_URL
    try:
        candidate = _create_sqlalchemy_engine(target_url)
        with candidate.connect() as conn:
            conn.execute(text("SELECT 1"))
        _engine = candidate
        _active_backend = "mysql" if target_url.startswith("mysql") else "sqlite"
        logger.info("Connected to %s database.", _active_backend.upper())
    except Exception as exc:
        if target_url.startswith("sqlite") or settings.STRICT_MYSQL:
            logger.error("Database connection failed (%s): %s", target_url, exc)
            raise
        logger.warning(
            "MySQL unavailable (%s). Falling back to local SQLite at %s. "
            "Set STRICT_MYSQL=true to require MySQL.",
            exc,
            SQLITE_DB_PATH,
        )
        _engine = _create_sqlalchemy_engine(settings.SQLITE_FALLBACK_URL)
        _active_backend = "sqlite"

    _SessionLocal = sessionmaker(
        bind=_engine,
        autoflush=False,
        autocommit=False,
        expire_on_commit=False,
        future=True,
    )
    return _engine


def get_database_backend() -> str:
    """Return active database backend name ('mysql' or 'sqlite')."""
    if _engine is None:
        _ensure_engine()
    return _active_backend


def init_db() -> None:
    """Create database tables if they do not exist yet."""
    engine = _ensure_engine()
    Base.metadata.create_all(bind=engine)
    # Lightweight schema migration for existing SQLite databases missing area_density
    if _active_backend == "sqlite":
        with engine.begin() as conn:
            cols = [
                row[1]
                for row in conn.execute(text("PRAGMA table_info(analyses)")).fetchall()
            ]
            if "area_density" not in cols:
                conn.execute(
                    text("ALTER TABLE analyses ADD COLUMN area_density REAL NOT NULL DEFAULT 0.0")
                )


@contextmanager
def get_db() -> Generator[Session, None, None]:
    """Provide a transactional SQLAlchemy session."""
    init_db()
    assert _SessionLocal is not None
    session = _SessionLocal()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


def _serialize_row(row: AnalysisRecord) -> Dict[str, Any]:
    report_obj = json.loads(row.report_json) if row.report_json else None
    return {
        "id": row.id,
        "fileName": row.file_name,
        "analyzedAt": row.analyzed_at,
        "mode": row.mode,
        "severityScore": row.severity_score,
        "severityLabel": row.severity_label,
        "averageConfidence": row.average_confidence,
        "totalDetections": row.total_detections,
        "areaDensity": row.area_density,
        "categoryCounts": json.loads(row.category_counts or "{}"),
        "detections": json.loads(row.detections_json or "[]"),
        "annotatedImage": row.annotated_image,
        "report": report_obj,
        "deviceLocation": report_obj.get("deviceLocation") if report_obj else None,
    }


def save_analysis_record(record: Dict[str, Any]) -> None:
    """Persist an analysis result and its child detection rows into MySQL/SQLite."""
    detections_list = [
        d if isinstance(d, dict) else d.model_dump()
        for d in record.get("detections", [])
    ]
    report_obj = record.get("report")
    if report_obj is not None and not isinstance(report_obj, dict):
        report_obj = report_obj.model_dump()

    with get_db() as session:
        existing = session.get(AnalysisRecord, record["id"])
        if existing is not None:
            session.delete(existing)
            session.flush()

        analysis_row = AnalysisRecord(
            id=record["id"],
            file_name=record["fileName"],
            analyzed_at=record["analyzedAt"],
            mode=record.get("mode", "yolov8"),
            severity_score=int(record["severityScore"]),
            severity_label=record["severityLabel"],
            average_confidence=float(record["averageConfidence"]),
            total_detections=len(detections_list),
            area_density=float(record.get("areaDensity", 0.0)),
            category_counts=json.dumps(record.get("categoryCounts", {})),
            detections_json=json.dumps(detections_list),
            annotated_image=record.get("annotatedImage"),
            report_json=json.dumps(report_obj) if report_obj else None,
        )
        for det in detections_list:
            box = det.get("box", {})
            analysis_row.detection_items.append(
                DetectionRecord(
                    detection_uid=str(det.get("id", "det")),
                    category=str(det.get("category", "Other plastics")),
                    raw_category=str(det.get("rawCategory", det.get("category", "other_plastic"))),
                    confidence=float(det.get("confidence", 0.0)),
                    box_x=float(box.get("x", 0.0)),
                    box_y=float(box.get("y", 0.0)),
                    box_width=float(box.get("width", 0.0)),
                    box_height=float(box.get("height", 0.0)),
                )
            )
        session.add(analysis_row)


def get_recent_analyses(limit: int = 50) -> List[Dict[str, Any]]:
    """Return the most recent analyses ordered newest first."""
    with get_db() as session:
        rows = (
            session.query(AnalysisRecord)
            .order_by(AnalysisRecord.created_at.desc())
            .limit(limit)
            .all()
        )
        return [_serialize_row(r) for r in rows]


def get_analysis_by_id(analysis_id: str) -> Optional[Dict[str, Any]]:
    """Retrieve a single analysis record by ID."""
    with get_db() as session:
        row = session.get(AnalysisRecord, analysis_id)
        return _serialize_row(row) if row else None


def delete_analysis_record(analysis_id: str) -> bool:
    """Delete an analysis record (cascades to child detection rows)."""
    with get_db() as session:
        row = session.get(AnalysisRecord, analysis_id)
        if not row:
            return False
        session.delete(row)
        return True


def clear_all_analyses() -> bool:
    """Delete all stored analyses."""
    with get_db() as session:
        session.query(DetectionRecord).delete()
        session.query(AnalysisRecord).delete()
        return True
