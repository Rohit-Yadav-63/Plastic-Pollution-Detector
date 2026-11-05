import os
from pathlib import Path

# Paths
BACKEND_DIR = Path(__file__).resolve().parent.parent
PROJECT_ROOT = BACKEND_DIR.parent
DEFAULT_MODEL_PATH = PROJECT_ROOT / "ml" / "model" / "best.pt"

# Configure YOLO user config directory inside workspace to ensure write access
YOLO_CONFIG_DIR = Path(os.getenv("YOLO_CONFIG_DIR", str(PROJECT_ROOT / ".yolo" / "Ultralytics")))
YOLO_CONFIG_DIR.mkdir(parents=True, exist_ok=True)
os.environ["YOLO_CONFIG_DIR"] = str(YOLO_CONFIG_DIR.parent)

class Settings:
    PROJECT_NAME: str = "Plastic Pollution Analyzer API"
    VERSION: str = "1.0.0"
    API_PREFIX: str = "/api"
    
    # Model configuration
    MODEL_PATH: Path = Path(os.getenv("MODEL_PATH", str(DEFAULT_MODEL_PATH)))
    CONFIDENCE_THRESHOLD: float = float(os.getenv("CONFIDENCE_THRESHOLD", "0.08"))
    IOU_THRESHOLD: float = float(os.getenv("IOU_THRESHOLD", "0.45"))
    IMG_SIZE: int = int(os.getenv("IMG_SIZE", "512"))
    
    # Server configuration
    HOST: str = os.getenv("HOST", "0.0.0.0")
    PORT: int = int(os.getenv("PORT", "8000"))
    
    # CORS
    CORS_ORIGINS: list[str] = [
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:3000",
        "http://127.0.0.1:3000",
        "http://localhost:8000",
        "http://127.0.0.1:8000",
        "*",  # Allow any origin during development
    ]

settings = Settings()

