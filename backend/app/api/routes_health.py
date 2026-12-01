from fastapi import APIRouter

from ..config import settings
from ..db.database import get_database_backend
from ..models.schemas import HealthResponse
from ..services.detector import PlasticDetector

router = APIRouter(tags=["Health"])


@router.get("/health", response_model=HealthResponse)
async def health_check():
    detector = PlasticDetector.get_instance()
    return HealthResponse(
        status="healthy" if detector.is_loaded else "degraded",
        version=settings.VERSION,
        modelLoaded=detector.is_loaded,
        isPlasticModel=detector.is_plastic_model,
        databaseBackend=get_database_backend(),
        modelPath=str(settings.MODEL_PATH),
        classes=detector.classes,
    )
