from fastapi import APIRouter, UploadFile, File, Query, HTTPException, status
from fastapi.responses import Response
import base64
from typing import Optional

from ..services.yolo_service import YOLOAnalyzer
from ..models.schemas import AnalysisResponse
from ..db.database import save_analysis_record

router = APIRouter(tags=["Analysis"])

ALLOWED_IMAGE_TYPES = {
    "image/jpeg",
    "image/png",
    "image/webp",
    "image/bmp",
    "image/tiff",
}
MAX_FILE_SIZE = 15 * 1024 * 1024  # 15 MB

@router.post("/analyze", response_model=AnalysisResponse)
async def analyze_image(
    file: UploadFile = File(..., description="Image file to analyze for plastic waste"),
    confidence: Optional[float] = Query(
        None,
        ge=0.05,
        le=0.95,
        description="Confidence threshold (defaults to 0.25)",
    ),
):
    if not file.filename:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No filename supplied with uploaded file.",
        )

    # Validate content type if provided
    if file.content_type and file.content_type not in ALLOWED_IMAGE_TYPES:
        # Fallback check on file extension
        ext = file.filename.split(".")[-1].lower() if "." in file.filename else ""
        if ext not in ["jpg", "jpeg", "png", "webp", "bmp", "tiff"]:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Unsupported file format '{file.content_type}'. Please upload a valid JPEG, PNG, or WebP image.",
            )

    contents = await file.read()
    if len(contents) == 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="The uploaded image file is empty.",
        )

    if len(contents) > MAX_FILE_SIZE:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail="Image file exceeds maximum allowable size of 15 MB.",
        )

    analyzer = YOLOAnalyzer.get_instance()
    if not analyzer.is_loaded:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="YOLO detection model is not currently available.",
        )

    try:
        response = analyzer.analyze(
            image_bytes=contents,
            filename=file.filename,
            conf_threshold=confidence,
        )
        try:
            save_analysis_record(response.model_dump())
        except Exception as db_err:
            # Non-blocking log if db write fails
            print(f"Warning: could not persist analysis to database: {db_err}")
        return response
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(e),
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to process image: {str(e)}",
        )

@router.post("/analyze/visual")
async def analyze_and_return_image(
    file: UploadFile = File(...),
    confidence: Optional[float] = Query(None, ge=0.05, le=0.95),
):
    """Directly returns the annotated JPEG image binary."""
    contents = await file.read()
    analyzer = YOLOAnalyzer.get_instance()
    if not analyzer.is_loaded:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="YOLO model is not loaded.",
        )

    result = analyzer.analyze(
        image_bytes=contents,
        filename=file.filename or "image.jpg",
        conf_threshold=confidence,
    )

    if not result.annotatedImage:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Could not generate annotated image.",
        )

    # Decode base64 to binary
    header, b64data = result.annotatedImage.split(",", 1)
    image_bytes = base64.b64decode(b64data)
    return Response(content=image_bytes, media_type="image/jpeg")

