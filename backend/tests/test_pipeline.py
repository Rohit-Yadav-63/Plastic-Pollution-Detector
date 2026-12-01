import sys
from pathlib import Path

# Add backend directory to path
backend_dir = Path(__file__).resolve().parent.parent
if str(backend_dir) not in sys.path:
    sys.path.insert(0, str(backend_dir))

from app.db.database import (
    DB_PATH,
    delete_analysis_record,
    get_analysis_by_id,
    get_recent_analyses,
    init_db,
    save_analysis_record,
)
from app.models.schemas import BoundingBox, DetectionItem
from app.services.detector import PlasticDetector
from app.services.severity import calculate_severity


def test_database():
    print("Testing SQLAlchemy database layer...")
    init_db()

    dummy_record = {
        "id": "test-db-1",
        "fileName": "test.jpg",
        "analyzedAt": "2026-11-05T00:00:00Z",
        "mode": "yolov8",
        "severityScore": 45,
        "severityLabel": "Medium",
        "averageConfidence": 0.82,
        "areaDensity": 0.14,
        "categoryCounts": {"Plastic bottles": 2},
        "detections": [
            {
                "id": "det-1",
                "category": "Plastic bottles",
                "rawCategory": "plastic_bottle",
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
    assert item["areaDensity"] == 0.14

    recent = get_recent_analyses(5)
    assert any(x["id"] == "test-db-1" for x in recent)

    deleted = delete_analysis_record("test-db-1")
    assert deleted is True, "Failed to delete record"
    assert get_analysis_by_id("test-db-1") is None
    print("✓ Database CRUD operations verified successfully.")


def test_plastic_class_filtering_and_mapping():
    print("Testing strict plastic-only class filtering...")
    # Valid 9-class & legacy labels must map cleanly
    assert PlasticDetector._map_plastic_class("plastic_bottle") == ("plastic_bottle", "Plastic bottles")
    assert PlasticDetector._map_plastic_class("polythene_bag") == ("polythene_bag", "Polyethylene carrier bags")
    assert PlasticDetector._map_plastic_class("wrapper") == ("wrapper", "Food & snack wrappers")
    assert PlasticDetector._map_plastic_class("straw") == ("straw", "Straws & micro-cutlery")
    assert PlasticDetector._map_plastic_class("styrofoam") == ("styrofoam", "Expanded polystyrene (EPS)")
    assert PlasticDetector._map_plastic_class("fishing_net") == ("fishing_net", "Fishing nets")
    assert PlasticDetector._map_plastic_class("bottle_cap") == ("bottle_cap", "Other plastics")
    assert PlasticDetector._map_plastic_class("other_plastic") == ("other_plastic", "Other plastics")

    # Non-plastic / COCO classes must be strictly rejected
    for non_plastic in ["fish", "person", "car", "bicycle", "boat", "dog", "bird", "chair"]:
        assert PlasticDetector._map_plastic_class(non_plastic) is None, f"Should reject {non_plastic}"
    print("✓ Plastic-only class filter verified.")


def test_severity_scoring():
    print("Testing severity scoring (count + class weight + spatial density)...")
    empty = calculate_severity([], 0.0)
    assert empty.score == 0 and empty.label == "Low"

    single_bottle = calculate_severity(
        [
            DetectionItem(
                id="det-1",
                category="Plastic bottles",
                rawCategory="plastic_bottle",
                confidence=0.85,
                box=BoundingBox(x=0.1, y=0.1, width=0.1, height=0.2),
            )
        ],
        avg_confidence=0.85,
    )
    assert 1 <= single_bottle.score < 35 and single_bottle.label == "Low"

    heavy_pollution = calculate_severity(
        [
            DetectionItem(
                id=f"det-{i}",
                category="Fishing nets" if i % 2 == 0 else "Polyethylene carrier bags",
                rawCategory="fishing_net" if i % 2 == 0 else "plastic_bag",
                confidence=0.88,
                box=BoundingBox(x=0.05 * i, y=0.1, width=0.2, height=0.3),
            )
            for i in range(6)
        ],
        avg_confidence=0.88,
    )
    assert heavy_pollution.score >= 65 and heavy_pollution.label == "High"
    assert heavy_pollution.area_density > 0.25
    print(f"✓ Severity scoring verified (single={single_bottle.score}/{single_bottle.label}, heavy={heavy_pollution.score}/{heavy_pollution.label}).")


def test_yolo_detector():
    print("Testing PlasticDetector YOLOv8 inference...")
    detector = PlasticDetector.get_instance()
    assert detector.is_loaded, "Model failed to load"
    print(f"Loaded model classes: {detector.classes} (is_plastic_model={detector.is_plastic_model})")

    sample_img = backend_dir.parent / "ml" / "results" / "-10_jpg.rf.3212d4eb1a67e69dd8fe158bc9a64263.jpg"
    assert sample_img.exists(), f"Sample image missing at {sample_img}"

    with open(sample_img, "rb") as f:
        data = detector.analyze(f.read(), filename="sample_shoreline.jpg")

    assert data.mode == "yolov8"
    assert data.isSimulated is False
    assert len(data.detections) > 0, "Expected plastic waste detections"
    assert "Plastic bottles" in data.categoryCounts
    assert data.severityLabel in ["Low", "Medium", "High"]
    assert data.annotatedImage.startswith("data:image/jpeg;base64,")
    assert len(data.report.recommendations) > 0
    print(f"✓ YOLO analysis verified: {len(data.detections)} objects detected, severity={data.severityLabel} ({data.severityScore}/100)")


if __name__ == "__main__":
    test_database()
    test_plastic_class_filtering_and_mapping()
    test_severity_scoring()
    test_yolo_detector()
    print("\n==========================================")
    print(" ALL BACKEND & MODEL PIPELINE TESTS PASSED")
    print("==========================================")
