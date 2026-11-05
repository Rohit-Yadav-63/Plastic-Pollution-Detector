import sys
from pathlib import Path

# Add backend directory to path
backend_dir = Path(__file__).resolve().parent.parent
if str(backend_dir) not in sys.path:
    sys.path.insert(0, str(backend_dir))

from app.db.database import (
    init_db,
    save_analysis_record,
    get_recent_analyses,
    get_analysis_by_id,
    delete_analysis_record,
    DB_PATH,
)
from app.services.yolo_service import YOLOAnalyzer

def test_database():
    print("Testing SQLite database...")
    init_db()
    assert DB_PATH.exists(), f"Database file not created at {DB_PATH}"

    dummy_record = {
        "id": "test-db-1",
        "fileName": "test.jpg",
        "analyzedAt": "2026-11-05T00:00:00Z",
        "mode": "yolov8",
        "severityScore": 45,
        "severityLabel": "Medium",
        "averageConfidence": 0.82,
        "categoryCounts": {"Plastic bottles": 2},
        "detections": [
            {
                "id": "det-1",
                "category": "Plastic bottles",
                "rawCategory": "plastic bottle",
                "confidence": 0.82,
                "box": {"x": 0.1, "y": 0.1, "width": 0.2, "height": 0.3},
            }
        ],
        "annotatedImage": "data:image/jpeg;base64,dummy",
        "report": {"recommendations": ["Cleanup"], "environmentalImpact": "Moderate"},
    }

    save_analysis_record(dummy_record)
    item = get_analysis_by_id("test-db-1")
    assert item is not None, "Failed to retrieve saved record by ID"
    assert item["fileName"] == "test.jpg"
    assert item["categoryCounts"]["Plastic bottles"] == 2

    recent = get_recent_analyses(5)
    assert any(x["id"] == "test-db-1" for x in recent)

    deleted = delete_analysis_record("test-db-1")
    assert deleted is True, "Failed to delete record"
    assert get_analysis_by_id("test-db-1") is None
    print("✓ SQLite database operations verified successfully.")

def test_yolo_analyzer():
    print("Testing YOLO Model and Computer Vision Analyzer...")
    analyzer = YOLOAnalyzer.get_instance()
    assert analyzer.is_loaded, "Model failed to load"
    print(f"Loaded model classes: {analyzer.classes}")

    sample_img = backend_dir.parent / "ml" / "results" / "-10_jpg.rf.3212d4eb1a67e69dd8fe158bc9a64263.jpg"
    assert sample_img.exists(), f"Sample image missing at {sample_img}"

    with open(sample_img, "rb") as f:
        data = analyzer.analyze(f.read(), filename="sample_shoreline.jpg")

    assert data.mode == "yolov8"
    assert data.isSimulated is False
    assert len(data.detections) > 0, "Expected plastic waste detections"
    assert "Plastic bottles" in data.categoryCounts
    assert data.severityLabel in ["Low", "Medium", "High"]
    assert data.annotatedImage.startswith("data:image/jpeg;base64,")
    assert len(data.report.recommendations) > 0
    print(f"✓ YOLO analysis verified: {len(data.detections)} objects detected, severity={data.severityLabel} ({data.severityScore}/100)")
    print(f"✓ Annotated image visual generated ({len(data.annotatedImage)} bytes base64 data URL)")

if __name__ == "__main__":
    test_database()
    test_yolo_analyzer()
    print("\n==========================================")
    print(" ALL BACKEND & MODEL PIPELINE TESTS PASSED")
    print("==========================================")

