import sys
from pathlib import Path

# Add backend directory to path
backend_dir = Path(__file__).resolve().parent.parent
if str(backend_dir) not in sys.path:
    sys.path.insert(0, str(backend_dir))

import unittest
from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)

def test_root():
    response = client.get("/")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "online"
    assert data["modelLoaded"] is True

def test_health():
    response = client.get("/api/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "healthy"
    assert data["modelLoaded"] is True
    assert "plastic bottle" in data["classes"]

def test_analyze_sample_image():
    sample_path = Path(__file__).resolve().parent.parent.parent / "ml" / "results" / "-10_jpg.rf.3212d4eb1a67e69dd8fe158bc9a64263.jpg"
    assert sample_path.exists(), f"Sample image not found at {sample_path}"

    with open(sample_path, "rb") as f:
        response = client.post(
            "/api/analyze",
            files={"file": ("test_sample.jpg", f, "image/jpeg")},
        )

    assert response.status_code == 200, response.text
    data = response.json()

    assert data["mode"] == "yolov8"
    assert data["isSimulated"] is False
    assert data["fileName"] == "test_sample.jpg"
    assert isinstance(data["detections"], list)
    assert len(data["detections"]) > 0
    assert "Plastic bottles" in data["categoryCounts"]
    assert data["categoryCounts"]["Plastic bottles"] > 0
    assert data["severityScore"] > 0
    assert data["severityLabel"] in ["Low", "Medium", "High"]
    assert data["annotatedImage"].startswith("data:image/jpeg;base64,")
    assert data["report"] is not None
    assert len(data["report"]["recommendations"]) > 0

    first_det = data["detections"][0]
    box = first_det["box"]
    assert 0.0 <= box["x"] <= 1.0
    assert 0.0 <= box["y"] <= 1.0
    assert 0.0 < box["width"] <= 1.0
    assert 0.0 < box["height"] <= 1.0

def test_analyze_empty_file():
    response = client.post(
        "/api/analyze",
        files={"file": ("empty.jpg", b"", "image/jpeg")},
    )
    assert response.status_code == 400

if __name__ == "__main__":
    test_root()
    print("✓ test_root passed")
    test_health()
    print("✓ test_health passed")
    test_analyze_sample_image()
    print("✓ test_analyze_sample_image passed")
    test_analyze_empty_file()
    print("✓ test_analyze_empty_file passed")
    print("\nALL BACKEND TESTS PASSED!")
