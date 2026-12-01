import asyncio
import sys
from pathlib import Path

import httpx

# Add backend directory to path
backend_dir = Path(__file__).resolve().parent.parent
if str(backend_dir) not in sys.path:
    sys.path.insert(0, str(backend_dir))

from app.main import app, lifespan


async def run_all_tests():
    async with lifespan(app):
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            # 1. Root endpoint
            response = await client.get("/")
            assert response.status_code == 200
            data = response.json()
            assert data["status"] == "online"
            assert data["modelLoaded"] is True
            assert data["isPlasticModel"] is True
            assert data["databaseBackend"] in ("mysql", "sqlite")
            print("✓ test_root passed")

            # 2. Health endpoint
            response = await client.get("/api/health")
            assert response.status_code == 200
            data = response.json()
            assert data["status"] == "healthy"
            assert data["modelLoaded"] is True
            assert data["isPlasticModel"] is True
            assert len(data["classes"]) > 0
            print("✓ test_health passed")

            # 3. Analyze sample image via both /api/analyze and /analyze
            sample_path = (
                Path(__file__).resolve().parent.parent.parent
                / "ml"
                / "results"
                / "-10_jpg.rf.3212d4eb1a67e69dd8fe158bc9a64263.jpg"
            )
            assert sample_path.exists(), f"Sample image not found at {sample_path}"
            image_bytes = sample_path.read_bytes()

            for route in ["/api/analyze", "/analyze"]:
                response = await client.post(
                    route,
                    files={"file": ("test_sample.jpg", image_bytes, "image/jpeg")},
                )
                assert response.status_code == 200, f"{route} failed: {response.text}"
                data = response.json()

                assert data["mode"] == "yolov8"
                assert data["isSimulated"] is False
                assert data["fileName"] == "test_sample.jpg"
                assert isinstance(data["detections"], list)
                assert len(data["detections"]) > 0
                assert "Plastic bottles" in data["categoryCounts"]
                assert data["categoryCounts"]["Plastic bottles"] > 0
                assert 1 <= data["severityScore"] <= 100
                assert data["severityLabel"] in ["Low", "Medium", "High"]
                assert data["areaDensity"] > 0
                assert data["annotatedImage"].startswith("data:image/jpeg;base64,")
                assert data["report"] is not None
                assert len(data["report"]["recommendations"]) > 0

                box = data["detections"][0]["box"]
                assert 0.0 <= box["x"] <= 1.0
                assert 0.0 <= box["y"] <= 1.0
                assert 0.0 < box["width"] <= 1.0
                assert 0.0 < box["height"] <= 1.0

                # Verify DB persistence via /api/history
                hist_resp = await client.get(f"/api/history/{data['id']}")
                assert hist_resp.status_code == 200
                assert hist_resp.json()["id"] == data["id"]

                # Clean up test record
                del_resp = await client.delete(f"/api/history/{data['id']}")
                assert del_resp.status_code == 200
            print("✓ test_analyze_sample_image_both_routes passed")

            # 4. Empty file rejection
            response = await client.post(
                "/api/analyze",
                files={"file": ("empty.jpg", b"", "image/jpeg")},
            )
            assert response.status_code == 400
            print("✓ test_analyze_empty_file passed")

    print("\nALL BACKEND TESTS PASSED!")


if __name__ == "__main__":
    asyncio.run(run_all_tests())
