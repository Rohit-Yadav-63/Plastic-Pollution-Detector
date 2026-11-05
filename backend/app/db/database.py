import sqlite3
import json
from pathlib import Path
from typing import List, Dict, Any, Optional

from ..config import BACKEND_DIR

DB_DIR = BACKEND_DIR / "data"
DB_DIR.mkdir(parents=True, exist_ok=True)
DB_PATH = DB_DIR / "plastic_analyzer.db"

def get_connection():
    conn = sqlite3.connect(str(DB_PATH))
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    with get_connection() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS analyses (
                id TEXT PRIMARY KEY,
                file_name TEXT NOT NULL,
                analyzed_at TEXT NOT NULL,
                mode TEXT DEFAULT 'yolov8',
                severity_score INTEGER NOT NULL,
                severity_label TEXT NOT NULL,
                average_confidence REAL NOT NULL,
                total_detections INTEGER NOT NULL,
                category_counts TEXT NOT NULL,
                detections_json TEXT NOT NULL,
                annotated_image TEXT,
                report_json TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
        conn.commit()

def save_analysis_record(record: Dict[str, Any]):
    init_db()
    with get_connection() as conn:
        conn.execute(
            """
            INSERT OR REPLACE INTO analyses (
                id, file_name, analyzed_at, mode, severity_score, severity_label,
                average_confidence, total_detections, category_counts, detections_json,
                annotated_image, report_json
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                record["id"],
                record["fileName"],
                record["analyzedAt"],
                record.get("mode", "yolov8"),
                record["severityScore"],
                record["severityLabel"],
                record["averageConfidence"],
                len(record.get("detections", [])),
                json.dumps(record.get("categoryCounts", {})),
                json.dumps([d if isinstance(d, dict) else d.model_dump() for d in record.get("detections", [])]),
                record.get("annotatedImage"),
                json.dumps(record.get("report") if isinstance(record.get("report"), dict) else (record["report"].model_dump() if record.get("report") else {})),
            ),
        )
        conn.commit()

def get_recent_analyses(limit: int = 50) -> List[Dict[str, Any]]:
    init_db()
    with get_connection() as conn:
        cursor = conn.execute(
            "SELECT * FROM analyses ORDER BY created_at DESC LIMIT ?",
            (limit,),
        )
        rows = cursor.fetchall()
        results = []
        for r in rows:
            results.append({
                "id": r["id"],
                "fileName": r["file_name"],
                "analyzedAt": r["analyzed_at"],
                "mode": r["mode"],
                "severityScore": r["severity_score"],
                "severityLabel": r["severity_label"],
                "averageConfidence": r["average_confidence"],
                "totalDetections": r["total_detections"],
                "categoryCounts": json.loads(r["category_counts"]),
                "detections": json.loads(r["detections_json"]),
                "annotatedImage": r["annotated_image"],
                "report": json.loads(r["report_json"]) if r["report_json"] else None,
            })
        return results

def get_analysis_by_id(analysis_id: str) -> Optional[Dict[str, Any]]:
    init_db()
    with get_connection() as conn:
        cursor = conn.execute(
            "SELECT * FROM analyses WHERE id = ?",
            (analysis_id,),
        )
        r = cursor.fetchone()
        if not r:
            return None
        return {
            "id": r["id"],
            "fileName": r["file_name"],
            "analyzedAt": r["analyzed_at"],
            "mode": r["mode"],
            "severityScore": r["severity_score"],
            "severityLabel": r["severity_label"],
            "averageConfidence": r["average_confidence"],
            "totalDetections": r["total_detections"],
            "categoryCounts": json.loads(r["category_counts"]),
            "detections": json.loads(r["detections_json"]),
            "annotatedImage": r["annotated_image"],
            "report": json.loads(r["report_json"]) if r["report_json"] else None,
        }

def delete_analysis_record(analysis_id: str) -> bool:
    init_db()
    with get_connection() as conn:
        cursor = conn.execute("DELETE FROM analyses WHERE id = ?", (analysis_id,))
        conn.commit()
        return cursor.rowcount > 0

def clear_all_analyses() -> bool:
    init_db()
    with get_connection() as conn:
        conn.execute("DELETE FROM analyses")
        conn.commit()
        return True

