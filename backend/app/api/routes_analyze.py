import base64
import logging
from typing import Optional

from fastapi import APIRouter, File, Form, HTTPException, Query, UploadFile, status
from fastapi.responses import Response

from ..db.database import save_analysis_record
from ..models.schemas import AnalysisResponse, DeviceLocation
from ..services.detector import PlasticDetector

logger = logging.getLogger(__name__)
router = APIRouter(tags=["Analysis"])

ALLOWED_IMAGE_TYPES = {
    "image/jpeg",
    "image/jpg",
    "image/png",
    "image/webp",
    "image/bmp",
    "image/tiff",
}
ALLOWED_EXTENSIONS = {"jpg", "jpeg", "png", "webp", "bmp", "tiff"}
MAX_FILE_SIZE = 15 * 1024 * 1024  # 15 MB


async def _validate_and_read_image(file: UploadFile) -> bytes:
    if not file.filename:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No filename supplied with uploaded file.",
        )

    if file.content_type and file.content_type.lower() not in ALLOWED_IMAGE_TYPES:
        ext = file.filename.rsplit(".", 1)[-1].lower() if "." in file.filename else ""
        if ext not in ALLOWED_EXTENSIONS:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=(
                    f"Unsupported file format '{file.content_type}'. "
                    "Please upload a valid JPEG, PNG, WebP, BMP, or TIFF image."
                ),
            )

    contents = await file.read()
    if not contents:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="The uploaded image file is empty.",
        )

    if len(contents) > MAX_FILE_SIZE:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail="Image file exceeds maximum allowable size of 15 MB.",
        )

    return contents


@router.post("/analyze", response_model=AnalysisResponse)
async def analyze_image(
    file: UploadFile = File(..., description="Image file to analyze for plastic waste"),
    confidence: Optional[float] = Query(
        None,
        ge=0.05,
        le=0.95,
        description="Confidence threshold (defaults to 0.25)",
    ),
    latitude: Optional[float] = Form(None, ge=-90, le=90),
    longitude: Optional[float] = Form(None, ge=-180, le=180),
    location_accuracy: Optional[float] = Form(None, ge=0),
    location_captured_at: Optional[str] = Form(None, max_length=64),
):
    contents = await _validate_and_read_image(file)

    detector = PlasticDetector.get_instance()
    if not detector.is_loaded:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="YOLOv8 plastic detection model is not currently loaded.",
        )

    try:
        if (latitude is None) != (longitude is None):
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Latitude and longitude must be supplied together.",
            )
        device_location = (
            DeviceLocation(
                latitude=latitude,
                longitude=longitude,
                accuracy=location_accuracy,
                capturedAt=location_captured_at,
            )
            if latitude is not None and longitude is not None
            else None
        )
        response = detector.analyze(
            image_bytes=contents,
            filename=file.filename or "uploaded_image.jpg",
            conf_threshold=confidence,
            device_location=device_location,
        )
        try:
            save_analysis_record(response.model_dump())
        except Exception as db_err:
            logger.warning("Could not persist analysis %s to database: %s", response.id, db_err)
        return response
    except HTTPException:
        raise
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(exc),
        ) from exc
    except Exception as exc:
        logger.error("Failed to analyze image '%s': %s", file.filename, exc, exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to process image: {exc}",
        ) from exc


@router.post("/analyze/visual")
async def analyze_and_return_image(
    file: UploadFile = File(...),
    confidence: Optional[float] = Query(None, ge=0.05, le=0.95),
):
    """Directly return the annotated JPEG image binary."""
    contents = await _validate_and_read_image(file)
    detector = PlasticDetector.get_instance()
    if not detector.is_loaded:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="YOLOv8 model is not loaded.",
        )

    try:
        result = detector.analyze(
            image_bytes=contents,
            filename=file.filename or "image.jpg",
            conf_threshold=confidence,
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(exc),
        ) from exc

    if not result.annotatedImage:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Could not generate annotated image.",
        )

    _, b64data = result.annotatedImage.split(",", 1)
    image_bytes = base64.b64decode(b64data)
    return Response(content=image_bytes, media_type="image/jpeg")
