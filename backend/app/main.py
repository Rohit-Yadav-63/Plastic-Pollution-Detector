import logging
from contextlib import asynccontextmanager
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from .config import settings
from .api import api_router
from .services.yolo_service import YOLOAnalyzer
from .db.database import init_db

# Configure root logger
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger("plastic_analyzer")

@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup: Initialize DB and load YOLO model
    logger.info("Initializing Plastic Pollution Analyzer Backend...")
    try:
        init_db()
        logger.info("Database initialized successfully.")
    except Exception as e:
        logger.error(f"Failed to initialize database: {e}")
    analyzer = YOLOAnalyzer.get_instance()
    if analyzer.is_loaded:
        logger.info(f"YOLO model ready. Classes: {analyzer.classes}")
    else:
        logger.warning("YOLO model failed to load during startup.")
    yield
    # Shutdown
    logger.info("Shutting down Plastic Pollution Analyzer Backend.")

app = FastAPI(
    title=settings.PROJECT_NAME,
    version=settings.VERSION,
    description="High-performance backend for plastic waste detection using trained YOLOv8 computer vision.",
    lifespan=lifespan,
)

# CORS configuration
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Mount API router
app.include_router(api_router, prefix=settings.API_PREFIX)

@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    logger.error(f"Unhandled error processing {request.method} {request.url.path}: {exc}", exc_info=True)
    return JSONResponse(
        status_code=500,
        content={"detail": "An internal server error occurred while processing the request."},
    )

@app.get("/", tags=["Root"])
async def root():
    analyzer = YOLOAnalyzer.get_instance()
    return {
        "name": settings.PROJECT_NAME,
        "version": settings.VERSION,
        "status": "online",
        "modelLoaded": analyzer.is_loaded,
        "docsUrl": "/docs",
        "endpoints": {
            "analyze": f"{settings.API_PREFIX}/analyze",
            "health": f"{settings.API_PREFIX}/health",
        },
    }

