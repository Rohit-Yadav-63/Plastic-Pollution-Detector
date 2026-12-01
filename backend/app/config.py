import os
from pathlib import Path
from urllib.parse import quote_plus
from dotenv import load_dotenv

# Paths
BACKEND_DIR = Path(__file__).resolve().parent.parent
PROJECT_ROOT = BACKEND_DIR.parent
DEFAULT_MODEL_PATH = PROJECT_ROOT / "ml" / "model" / "best.pt"
SQLITE_DB_PATH = BACKEND_DIR / "data" / "plastic_analyzer.db"

# Load environment variables from backend/.env or project root .env if present
load_dotenv(BACKEND_DIR / ".env")
load_dotenv(PROJECT_ROOT / ".env")

# Configure YOLO user config directory inside workspace to ensure write access
YOLO_CONFIG_DIR = Path(
    os.getenv("YOLO_CONFIG_DIR", str(PROJECT_ROOT / ".yolo" / "Ultralytics"))
)
YOLO_CONFIG_DIR.mkdir(parents=True, exist_ok=True)
os.environ["YOLO_CONFIG_DIR"] = str(YOLO_CONFIG_DIR.parent)


def _build_database_url() -> str:
    """Resolve SQLAlchemy database URL (MySQL if configured, otherwise local SQLite)."""
    explicit_url = os.getenv("DATABASE_URL", "").strip()
    if explicit_url:
        return explicit_url

    mysql_host = os.getenv("MYSQL_HOST", "").strip()
    mysql_db = os.getenv("MYSQL_DATABASE", "").strip()
    mysql_user = os.getenv("MYSQL_USER", "").strip()
    mysql_password = os.getenv("MYSQL_PASSWORD", "")
    mysql_port = os.getenv("MYSQL_PORT", "3306").strip()

    if mysql_host and mysql_db and mysql_user:
        encoded_pw = quote_plus(mysql_password)
        return (
            f"mysql+pymysql://{mysql_user}:{encoded_pw}"
            f"@{mysql_host}:{mysql_port}/{mysql_db}?charset=utf8mb4"
        )

    SQLITE_DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    return f"sqlite:///{SQLITE_DB_PATH.as_posix()}"


class Settings:
    PROJECT_NAME: str = "PlastiScan AI — Plastic Pollution Analyzer API"
    VERSION: str = "2.0.0"
    API_PREFIX: str = "/api"

    # Model configuration
    MODEL_PATH: Path = Path(os.getenv("MODEL_PATH", str(DEFAULT_MODEL_PATH)))
    CONFIDENCE_THRESHOLD: float = float(os.getenv("CONFIDENCE_THRESHOLD", "0.25"))
    IOU_THRESHOLD: float = float(os.getenv("IOU_THRESHOLD", "0.45"))
    IMG_SIZE: int = int(os.getenv("IMG_SIZE", "640"))
    USE_TTA: bool = os.getenv("USE_TTA", "false").lower() in ("1", "true", "yes")

    # Database configuration
    DATABASE_URL: str = _build_database_url()
    STRICT_MYSQL: bool = os.getenv("STRICT_MYSQL", "false").lower() in ("1", "true", "yes")
    SQLITE_FALLBACK_URL: str = f"sqlite:///{SQLITE_DB_PATH.as_posix()}"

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
        "*",
    ]


settings = Settings()
