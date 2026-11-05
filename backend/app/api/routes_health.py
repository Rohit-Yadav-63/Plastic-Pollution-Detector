from fastapi import APIRouter
from ..config import settings
from ..services.yolo_service import YOLOAnalyzer
from ..models.schemas import HealthResponse

router = APIRouter(tags=["Health"])

@router.get("/health", response_model=HealthResponse)
async def health_check():
    analyzer = YOLOAnalyzer.get_instance()
    return HealthResponse(
        status="healthy" if analyzer.is_loaded else "degraded",
        version=settings.VERSION,
        modelLoaded=analyzer.is_loaded,
        modelPath=str(settings.MODEL_PATH),
        classes=analyzer.classes,
    )

