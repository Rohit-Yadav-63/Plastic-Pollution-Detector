import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from .api import api_router
from .api.routes_analyze import router as analyze_router
from .config import settings
from .db.database import get_database_backend, init_db
from .services.detector import PlasticDetector

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger("plastiscan_ai")


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Initializing PlastiScan AI Backend...")
    try:
        init_db()
        logger.info("Database initialized (%s).", get_database_backend().upper())
    except Exception as exc:
        logger.error("Failed to initialize database: %s", exc, exc_info=True)

    detector = PlasticDetector.get_instance()
    if detector.is_loaded:
        logger.info(
            "YOLOv8 detector ready (plastic_model=%s). Classes: %s",
            detector.is_plastic_model,
            detector.classes,
        )
    else:
        logger.warning("YOLOv8 model failed to load during startup.")

    yield
    logger.info("Shutting down PlastiScan AI Backend.")


app = FastAPI(
    title=settings.PROJECT_NAME,
    version=settings.VERSION,
    description="End-to-end backend for plastic waste detection using fine-tuned YOLOv8, severity scoring, and MySQL/SQLite persistence.",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Primary API routes used by React frontend (/api/analyze, /api/history, /api/health, /api/auth)
app.include_router(api_router, prefix=settings.API_PREFIX)
# Direct alias so POST /analyze and POST /analyze/visual also work directly
app.include_router(analyze_router)


@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    logger.error(
        "Unhandled error processing %s %s: %s",
        request.method,
        request.url.path,
        exc,
        exc_info=True,
    )
    return JSONResponse(
        status_code=500,
        content={"detail": "An internal server error occurred while processing the request."},
    )


@app.get("/", tags=["Root"])
async def root():
    detector = PlasticDetector.get_instance()
    return {
        "name": settings.PROJECT_NAME,
        "version": settings.VERSION,
        "status": "online",
        "modelLoaded": detector.is_loaded,
        "isPlasticModel": detector.is_plastic_model,
        "databaseBackend": get_database_backend(),
        "docsUrl": "/docs",
        "endpoints": {
            "analyze": f"{settings.API_PREFIX}/analyze",
            "analyzeDirect": "/analyze",
            "health": f"{settings.API_PREFIX}/health",
            "history": f"{settings.API_PREFIX}/history",
        },
    }
